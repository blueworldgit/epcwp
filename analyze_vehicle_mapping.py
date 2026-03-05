"""
Analyze how products are mapped to vehicles
"""
import mysql.connector
import pandas as pd

DB_CONFIG = {
    'host': 'localhost',
    'database': 'maximport',
    'user': 'root',
    'password': ''
}

connection = mysql.connector.connect(**DB_CONFIG)
cursor = connection.cursor(dictionary=True)

print("="*80)
print("VEHICLE COMPATIBILITY SYSTEM ANALYSIS")
print("="*80)

# 1. Examine wp_sku_vin_mapping table structure
print("\n1. wp_sku_vin_mapping TABLE STRUCTURE:")
print("-"*80)
cursor.execute("DESCRIBE wp_sku_vin_mapping")
columns = cursor.fetchall()
for col in columns:
    print(f"  {col['Field']:20s} {col['Type']:20s} {col['Key']:10s} {col['Null']}")

# 2. Count total mappings
cursor.execute("SELECT COUNT(*) as count FROM wp_sku_vin_mapping")
total = cursor.fetchone()['count']
print(f"\nTotal vehicle mappings: {total:,}")

# 3. Sample data
print("\n2. SAMPLE VEHICLE MAPPINGS:")
print("-"*80)
cursor.execute("""
    SELECT * FROM wp_sku_vin_mapping 
    LIMIT 10
""")
samples = cursor.fetchall()
df = pd.DataFrame(samples)
print(df.to_string(index=False))

# 4. Unique SKUs and VINs
cursor.execute("SELECT COUNT(DISTINCT sku) as unique_skus FROM wp_sku_vin_mapping")
unique_skus = cursor.fetchone()['unique_skus']
cursor.execute("SELECT COUNT(DISTINCT vin) as unique_vins FROM wp_sku_vin_mapping")
unique_vins = cursor.fetchone()['unique_vins']

print(f"\n3. STATISTICS:")
print("-"*80)
print(f"  Unique SKUs: {unique_skus:,}")
print(f"  Unique VINs: {unique_vins:,}")
print(f"  Total mappings: {total:,}")
print(f"  Avg mappings per SKU: {total/unique_skus:.1f}")
print(f"  Avg mappings per VIN: {total/unique_vins:.1f}")

# 5. Sample VIN values to understand the format
print("\n4. SAMPLE VIN VALUES (Understanding Vehicle Identifiers):")
print("-"*80)
cursor.execute("""
    SELECT DISTINCT vin 
    FROM wp_sku_vin_mapping 
    ORDER BY vin
    LIMIT 20
""")
vin_samples = cursor.fetchall()
for v in vin_samples:
    print(f"  {v['vin']}")

# 6. Most common VINs (popular vehicles)
print("\n5. MOST POPULAR VEHICLES (by part count):")
print("-"*80)
cursor.execute("""
    SELECT vin, COUNT(*) as part_count
    FROM wp_sku_vin_mapping
    GROUP BY vin
    ORDER BY part_count DESC
    LIMIT 15
""")
popular_vins = cursor.fetchall()
for v in popular_vins:
    print(f"  {v['vin']:30s} - {v['part_count']:,} parts")

# 7. Sample: Which vehicles fit a specific SKU
print("\n6. EXAMPLE: Vehicles compatible with SKU '6947-14':")
print("-"*80)
cursor.execute("""
    SELECT vin FROM wp_sku_vin_mapping 
    WHERE sku = '6947-14'
    ORDER BY vin
""")
compatible_vehicles = cursor.fetchall()
if compatible_vehicles:
    print(f"  Found {len(compatible_vehicles)} compatible vehicles:")
    for v in compatible_vehicles[:10]:
        print(f"    - {v['vin']}")
    if len(compatible_vehicles) > 10:
        print(f"    ... and {len(compatible_vehicles)-10} more")
else:
    print("  No vehicles found for this SKU")

# 8. Check for taxonomy/terms (vehicle make/model structure)
print("\n7. VEHICLE TAXONOMY (pa_variant attribute):")
print("-"*80)
cursor.execute("""
    SELECT t.name, t.slug, tt.count
    FROM wp_terms t
    JOIN wp_term_taxonomy tt ON t.term_id = tt.term_id
    WHERE tt.taxonomy = 'pa_variant'
    ORDER BY tt.count DESC
    LIMIT 20
""")
variants = cursor.fetchall()
if variants:
    print(f"  Found {len(variants)} vehicle variants:")
    for v in variants:
        print(f"    {v['name']:50s} (slug: {v['slug']:30s}) - {v['count']} products")
else:
    print("  No pa_variant taxonomy found")

# 9. Check product attributes
print("\n8. OTHER VEHICLE-RELATED ATTRIBUTES:")
print("-"*80)
cursor.execute("""
    SELECT DISTINCT taxonomy 
    FROM wp_term_taxonomy 
    WHERE taxonomy LIKE '%vehicle%' 
       OR taxonomy LIKE '%model%'
       OR taxonomy LIKE '%make%'
       OR taxonomy LIKE '%variant%'
""")
tax_types = cursor.fetchall()
if tax_types:
    for tax in tax_types:
        print(f"  - {tax['taxonomy']}")
else:
    print("  No vehicle-related taxonomies found")

cursor.close()
connection.close()

print("\n" + "="*80)
print("SUMMARY:")
print("="*80)
print("""
The wp_sku_vin_mapping table stores which parts (SKUs) fit which vehicles (VINs).
This creates a many-to-many relationship:
  - One SKU can fit multiple vehicles
  - One vehicle can use multiple SKUs (parts)

Your theme likely queries this table to show compatible parts when a customer
selects their vehicle model.
""")
