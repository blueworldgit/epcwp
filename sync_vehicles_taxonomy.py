"""
Sync wp_sku_vin_mapping to vehicles taxonomy
This will assign products to vehicle terms based on the VIN mapping table
"""
import mysql.connector
import re
from collections import defaultdict

DB_CONFIG = {
    'host': 'localhost',
    'database': 'maximport',
    'user': 'root',
    'password': ''
}

connection = mysql.connector.connect(**DB_CONFIG)
cursor = connection.cursor(dictionary=True)

print("="*80)
print("SYNCING VIN MAPPING TO VEHICLES TAXONOMY")
print("="*80)

# 1. Get all vehicle taxonomy terms
cursor.execute("""
    SELECT t.term_id, t.name, t.slug
    FROM wp_terms t
    JOIN wp_term_taxonomy tt ON t.term_id = tt.term_id
    WHERE tt.taxonomy = 'vehicles'
    ORDER BY t.name
""")
vehicle_terms = cursor.fetchall()
print(f"\nFound {len(vehicle_terms)} vehicle terms in taxonomy")

# Create mapping of vehicle names to term IDs
# We'll need fuzzy matching since names might not be exact
vehicle_name_map = {}
for term in vehicle_terms:
    # Normalize name for matching
    normalized = term['name'].upper()
    normalized = re.sub(r'\s*\(\d{4}.*?\)', '', normalized)  # Remove year suffixes
    normalized = normalized.strip()
    vehicle_name_map[normalized] = term['term_id']
    print(f"  {term['name']} → normalized: {normalized}")

# 2. Get unique vehicles from wp_sku_vin_mapping
cursor.execute("""
    SELECT DISTINCT vehicle_name, vehicle_year
    FROM wp_sku_vin_mapping
    ORDER BY vehicle_name
""")
vin_vehicles = cursor.fetchall()
print(f"\nFound {len(vin_vehicles)} unique vehicles in wp_sku_vin_mapping:")
for v in vin_vehicles:
    print(f"  {v['vehicle_name']} ({v['vehicle_year']})")

# 3. Map VIN vehicles to taxonomy terms
print("\n" + "="*80)
print("MATCHING VIN VEHICLES TO TAXONOMY TERMS")
print("="*80)

vehicle_mapping = {}  # vin_vehicle_name → term_id
for vin_vehicle in vin_vehicles:
    vin_name = vin_vehicle['vehicle_name'].upper().strip()
    
    # Try exact match first
    if vin_name in vehicle_name_map:
        vehicle_mapping[vin_vehicle['vehicle_name']] = vehicle_name_map[vin_name]
        print(f"✓ Exact match: {vin_vehicle['vehicle_name']} → term_id {vehicle_name_map[vin_name]}")
        continue
    
    # Try fuzzy matching
    found = False
    for norm_name, term_id in vehicle_name_map.items():
        # Check if one contains the other
        if norm_name in vin_name or vin_name in norm_name:
            vehicle_mapping[vin_vehicle['vehicle_name']] = term_id
            print(f"✓ Fuzzy match: {vin_vehicle['vehicle_name']} → term_id {term_id} ({norm_name})")
            found = True
            break
    
    if not found:
        print(f"✗ No match: {vin_vehicle['vehicle_name']}")

print(f"\nSuccessfully mapped {len(vehicle_mapping)} vehicles")

# 4. Get SKU to product ID mapping
print("\n" + "="*80)
print("BUILDING SKU → PRODUCT ID MAPPING")
print("="*80)

cursor.execute("""
    SELECT post_id, meta_value as sku
    FROM wp_postmeta
    WHERE meta_key = '_sku'
    AND meta_value != ''
""")
sku_mappings = cursor.fetchall()
sku_to_product = {row['sku']: row['post_id'] for row in sku_mappings}
print(f"Found {len(sku_to_product)} products with SKUs")

# 5. Build product → vehicles mapping from wp_sku_vin_mapping
print("\n" + "="*80)
print("BUILDING PRODUCT → VEHICLES ASSIGNMENT LIST")
print("="*80)

product_vehicles = defaultdict(set)  # product_id → set of term_ids

cursor.execute("""
    SELECT DISTINCT sku, vehicle_name
    FROM wp_sku_vin_mapping
""")
vin_mappings = cursor.fetchall()

mapped_count = 0
unmapped_skus = []

for mapping in vin_mappings:
    sku = mapping['sku']
    vehicle_name = mapping['vehicle_name']
    
    # Get product ID for this SKU
    if sku not in sku_to_product:
        unmapped_skus.append(sku)
        continue
    
    # Get term ID for this vehicle
    if vehicle_name not in vehicle_mapping:
        continue
    
    product_id = sku_to_product[sku]
    term_id = vehicle_mapping[vehicle_name]
    product_vehicles[product_id].add(term_id)
    mapped_count += 1

print(f"Successfully mapped {mapped_count} SKU→vehicle relationships")
print(f"Affecting {len(product_vehicles)} unique products")
print(f"Unmapped SKUs: {len(unmapped_skus)}")

if len(unmapped_skus) <= 20:
    print("\nUnmapped SKUs:")
    for sku in unmapped_skus[:20]:
        print(f"  {sku}")

# 6. Show preview before syncing
print("\n" + "="*80)
print("PREVIEW OF CHANGES")
print("="*80)

# Count products per term
term_product_counts = defaultdict(int)
for product_id, term_ids in product_vehicles.items():
    for term_id in term_ids:
        term_product_counts[term_id] += 1

print("\nProducts that will be assigned to each vehicle:")
for term in vehicle_terms:
    count = term_product_counts.get(term['term_id'], 0)
    print(f"  {term['name']:50s} → {count:4d} products")

# 7. Ask for confirmation
print("\n" + "="*80)
response = input("Sync these relationships to wp_term_relationships? (yes/no): ")
print("="*80)

if response.lower() != 'yes':
    print("Cancelled. No changes made.")
    cursor.close()
    connection.close()
    exit()

# 8. Clear existing vehicle term relationships
print("\nClearing existing vehicle term relationships...")
term_ids = [str(t['term_id']) for t in vehicle_terms]
if term_ids:
    cursor.execute(f"""
        DELETE FROM wp_term_relationships 
        WHERE term_taxonomy_id IN ({','.join(term_ids)})
    """)
    deleted = cursor.rowcount
    print(f"✓ Deleted {deleted} old relationships")

# 9. Insert new relationships
print("\nInserting new relationships...")
insert_count = 0
batch_size = 500

relationships = []
for product_id, term_ids in product_vehicles.items():
    for term_id in term_ids:
        relationships.append((product_id, term_id, 0))

# Insert in batches
for i in range(0, len(relationships), batch_size):
    batch = relationships[i:i+batch_size]
    cursor.executemany("""
        INSERT INTO wp_term_relationships (object_id, term_taxonomy_id, term_order)
        VALUES (%s, %s, %s)
    """, batch)
    insert_count += len(batch)
    print(f"  Batch {i//batch_size + 1}: {insert_count}/{len(relationships)} relationships")

connection.commit()

# 10. Update term counts
print("\nUpdating term counts...")
for term_id in term_ids:
    cursor.execute(f"""
        UPDATE wp_term_taxonomy 
        SET count = (
            SELECT COUNT(*) 
            FROM wp_term_relationships 
            WHERE term_taxonomy_id = {term_id}
        )
        WHERE term_id = {term_id}
    """)
connection.commit()
print("✓ Term counts updated")

# 11. Verify results
print("\n" + "="*80)
print("VERIFICATION - NEW COUNTS")
print("="*80)

cursor.execute("""
    SELECT t.name, tt.count
    FROM wp_terms t
    JOIN wp_term_taxonomy tt ON t.term_id = tt.term_id
    WHERE tt.taxonomy = 'vehicles'
    ORDER BY tt.count DESC, t.name
""")
results = cursor.fetchall()

for row in results:
    print(f"  {row['name']:50s} → {row['count']:4d} products")

cursor.close()
connection.close()

print("\n" + "="*80)
print("SYNC COMPLETE!")
print("="*80)
print("\nReload wp-admin/edit-tags.php?taxonomy=vehicles&post_type=product")
print("to see updated counts.")
