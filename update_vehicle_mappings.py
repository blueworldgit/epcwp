"""
Update wp_sku_vin_mapping table from JSON file

This script will replace the vehicle-to-parts mappings based on a JSON file.

Expected JSON format:
{
  "vehicles": [
    {
      "vin": "LSFAL11A4PA157987",
      "vin_pattern": "LSFAL11A",
      "vehicle_name": "MAXUS DELIVER 9 RWD LUX",
      "vehicle_year": "2023-2024",
      "skus": ["C00091604", "C00121531", "C00122541", ...]
    },
    {
      "vin": "LSKG5GL16KA060062",
      "vin_pattern": "LSKG5GL1",
      "vehicle_name": "MAXUS T90 EV",
      "vehicle_year": "2022-Present",
      "skus": ["B00003511", "C00285681", ...]
    }
  ]
}

Alternative simpler format (VIN → SKU list):
{
  "LSFAL11A4PA157987": ["C00091604", "C00121531", ...],
  "LSKG5GL16KA060062": ["B00003511", "C00285681", ...]
}
"""

import mysql.connector
import json
import sys
from collections import defaultdict

DB_CONFIG = {
    'host': 'localhost',
    'database': 'maximport',
    'user': 'root',
    'password': ''
}

def load_json_file(filename):
    """Load and parse JSON file"""
    with open(filename, 'r', encoding='utf-8') as f:
        return json.load(f)

def get_sku_to_product_mapping(cursor):
    """Build SKU → Product ID mapping from database"""
    cursor.execute("""
        SELECT post_id, meta_value as sku
        FROM wp_postmeta
        WHERE meta_key = '_sku'
        AND meta_value != ''
    """)
    results = cursor.fetchall()
    return {row['sku']: row['post_id'] for row in results}

def clear_existing_mappings(cursor, connection):
    """Clear all existing VIN mappings"""
    cursor.execute("SELECT COUNT(*) as count FROM wp_sku_vin_mapping")
    old_count = cursor.fetchone()['count']
    
    cursor.execute("TRUNCATE TABLE wp_sku_vin_mapping")
    connection.commit()
    
    return old_count

def insert_mappings(cursor, connection, mappings):
    """Insert new VIN mappings in batches"""
    batch_size = 500
    total = len(mappings)
    
    for i in range(0, total, batch_size):
        batch = mappings[i:i+batch_size]
        cursor.executemany("""
            INSERT INTO wp_sku_vin_mapping 
            (sku, vin, vin_pattern, vehicle_name, vehicle_year, variant_attribute, variation_id)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, batch)
        connection.commit()
        print(f"  Inserted batch {i//batch_size + 1}: {min(i+batch_size, total)}/{total} mappings")
    
    return total

def main():
    if len(sys.argv) < 2:
        print("Usage: python update_vehicle_mappings.py <json_file>")
        print("\nExample: python update_vehicle_mappings.py vehicles.json")
        sys.exit(1)
    
    json_file = sys.argv[1]
    
    print("="*80)
    print("UPDATE VEHICLE MAPPINGS FROM JSON")
    print("="*80)
    
    # Load JSON
    print(f"\nLoading JSON file: {json_file}")
    try:
        data = load_json_file(json_file)
    except FileNotFoundError:
        print(f"Error: File '{json_file}' not found")
        sys.exit(1)
    except json.JSONDecodeError as e:
        print(f"Error: Invalid JSON - {e}")
        sys.exit(1)
    
    # Connect to database
    print("Connecting to database...")
    connection = mysql.connector.connect(**DB_CONFIG)
    cursor = connection.cursor(dictionary=True)
    
    # Get SKU → Product ID mapping
    print("Building SKU → Product ID mapping...")
    sku_to_product = get_sku_to_product_mapping(cursor)
    print(f"  Found {len(sku_to_product)} products with SKUs")
    
    # Parse JSON and build mappings
    print("\nParsing JSON data...")
    mappings = []
    stats = defaultdict(int)
    
    # Detect JSON format
    if isinstance(data, dict) and "vehicles" in data:
        # Format 1: Detailed format with vehicle objects
        print("  Format: Detailed (with vehicle info)")
        vehicles = data["vehicles"]
        
        for vehicle in vehicles:
            vin = vehicle.get("vin", "")
            vin_pattern = vehicle.get("vin_pattern", vin[:8] if vin else "")
            vehicle_name = vehicle.get("vehicle_name", "Unknown")
            vehicle_year = vehicle.get("vehicle_year", "Unknown")
            skus = vehicle.get("skus", [])
            
            stats['vehicles'] += 1
            
            for sku in skus:
                # Get product_id for this SKU
                product_id = sku_to_product.get(sku)
                
                if not product_id:
                    stats['skus_not_found'] += 1
                    continue
                
                # Get variation_id if this product is a variation
                cursor.execute("""
                    SELECT ID FROM wp_posts
                    WHERE ID = %s AND post_type = 'product_variation'
                """, (product_id,))
                is_variation = cursor.fetchone()
                variation_id = product_id if is_variation else None
                
                mappings.append((
                    sku,
                    vin,
                    vin_pattern,
                    vehicle_name,
                    vehicle_year,
                    None,  # variant_attribute
                    variation_id
                ))
                stats['mappings'] += 1
    
    elif isinstance(data, dict):
        # Format 2: Simple VIN → SKU list
        print("  Format: Simple (VIN → SKU list)")
        
        for vin, skus in data.items():
            vin_pattern = vin[:8] if len(vin) >= 8 else vin
            stats['vehicles'] += 1
            
            # Try to get vehicle name from existing data
            cursor.execute("""
                SELECT DISTINCT vehicle_name, vehicle_year
                FROM wp_sku_vin_mapping
                WHERE vin = %s OR vin_pattern = %s
                LIMIT 1
            """, (vin, vin_pattern))
            existing = cursor.fetchone()
            
            vehicle_name = existing['vehicle_name'] if existing else f"Vehicle {vin_pattern}"
            vehicle_year = existing['vehicle_year'] if existing else "Unknown"
            
            for sku in skus:
                product_id = sku_to_product.get(sku)
                
                if not product_id:
                    stats['skus_not_found'] += 1
                    continue
                
                cursor.execute("""
                    SELECT ID FROM wp_posts
                    WHERE ID = %s AND post_type = 'product_variation'
                """, (product_id,))
                is_variation = cursor.fetchone()
                variation_id = product_id if is_variation else None
                
                mappings.append((
                    sku,
                    vin,
                    vin_pattern,
                    vehicle_name,
                    vehicle_year,
                    None,
                    variation_id
                ))
                stats['mappings'] += 1
    
    else:
        print("Error: Unrecognized JSON format")
        sys.exit(1)
    
    # Show preview
    print("\n" + "="*80)
    print("PREVIEW")
    print("="*80)
    print(f"Vehicles: {stats['vehicles']}")
    print(f"Total mappings: {stats['mappings']}")
    print(f"SKUs not found in database: {stats['skus_not_found']}")
    
    if stats['skus_not_found'] > 0:
        print("\n⚠️  Warning: Some SKUs in JSON don't exist in wp_postmeta")
        print("These will be skipped. Run sync_skus_auto.py first if needed.")
    
    # Show sample
    print("\nSample mappings (first 10):")
    for i, mapping in enumerate(mappings[:10]):
        sku, vin, vin_pattern, vehicle_name, vehicle_year, _, _ = mapping
        print(f"  {i+1}. {sku} → {vehicle_name} ({vehicle_year})")
    
    # Confirm
    print("\n" + "="*80)
    print("⚠️  WARNING: This will DELETE all existing wp_sku_vin_mapping data!")
    response = input("Continue? (type 'yes' to confirm): ")
    
    if response.lower() != 'yes':
        print("Cancelled. No changes made.")
        cursor.close()
        connection.close()
        sys.exit(0)
    
    # Clear existing data
    print("\nClearing existing mappings...")
    old_count = clear_existing_mappings(cursor, connection)
    print(f"  Deleted {old_count} old mappings")
    
    # Insert new data
    print("\nInserting new mappings...")
    new_count = insert_mappings(cursor, connection, mappings)
    print(f"✓ Inserted {new_count} new mappings")
    
    # Verify
    cursor.execute("SELECT COUNT(*) as count FROM wp_sku_vin_mapping")
    final_count = cursor.fetchone()['count']
    
    # Stats by vehicle
    print("\n" + "="*80)
    print("VERIFICATION - Parts per vehicle")
    print("="*80)
    
    cursor.execute("""
        SELECT vehicle_name, vehicle_year, COUNT(*) as part_count
        FROM wp_sku_vin_mapping
        GROUP BY vehicle_name, vehicle_year
        ORDER BY part_count DESC
    """)
    
    results = cursor.fetchall()
    for row in results:
        print(f"  {row['vehicle_name']:40s} ({row['vehicle_year']}) - {row['part_count']} parts")
    
    cursor.close()
    connection.close()
    
    print("\n" + "="*80)
    print("UPDATE COMPLETE!")
    print("="*80)
    print(f"Old mappings: {old_count}")
    print(f"New mappings: {final_count}")
    print(f"Vehicles: {len(results)}")
    
    print("\nNext steps:")
    print("1. Test frontend vehicle selector")
    print("2. Verify correct parts show for each vehicle")
    print("3. (Optional) Run sync_vehicles_taxonomy.py to update taxonomy counts")

if __name__ == "__main__":
    main()
