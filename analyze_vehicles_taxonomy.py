"""
Check vehicles taxonomy structure
"""
import mysql.connector

DB_CONFIG = {
    'host': 'localhost',
    'database': 'maximport',
    'user': 'root',
    'password': ''
}

connection = mysql.connector.connect(**DB_CONFIG)
cursor = connection.cursor(dictionary=True)

print("="*80)
print("VEHICLES TAXONOMY ANALYSIS")
print("="*80)

# Check vehicles taxonomy
cursor.execute("""
    SELECT t.term_id, t.name, t.slug, tt.count, tt.parent
    FROM wp_terms t
    JOIN wp_term_taxonomy tt ON t.term_id = tt.term_id
    WHERE tt.taxonomy = 'vehicles'
    ORDER BY tt.parent, t.name
""")

vehicles = cursor.fetchall()
print(f"\nFound {len(vehicles)} vehicle terms\n")

# Organize by parent/child
parents = [v for v in vehicles if v['parent'] == 0]
children_by_parent = {}
for v in vehicles:
    if v['parent'] != 0:
        if v['parent'] not in children_by_parent:
            children_by_parent[v['parent']] = []
        children_by_parent[v['parent']].append(v)

print("VEHICLE HIERARCHY:")
print("-"*80)
for parent in parents:
    print(f"\n{parent['name']} (ID: {parent['term_id']}) - {parent['count']} products")
    if parent['term_id'] in children_by_parent:
        for child in children_by_parent[parent['term_id']]:
            print(f"  └─ {child['name']} (ID: {child['term_id']}) - {child['count']} products")

# Example: Get products for a specific vehicle
print("\n" + "="*80)
print("EXAMPLE: Products for a specific vehicle")
print("="*80)
if vehicles:
    sample_vehicle = vehicles[0]
    cursor.execute("""
        SELECT p.ID, p.post_title
        FROM wp_posts p
        JOIN wp_term_relationships tr ON p.ID = tr.object_id
        WHERE tr.term_taxonomy_id = %s
        AND p.post_type = 'product'
        AND p.post_status = 'publish'
        LIMIT 10
    """, (sample_vehicle['term_id'],))
    
    products = cursor.fetchall()
    print(f"\nVehicle: {sample_vehicle['name']}")
    print(f"Products assigned ({len(products)} shown):")
    for p in products:
        print(f"  - [{p['ID']}] {p['post_title']}")

cursor.close()
connection.close()

print("\n" + "="*80)
print("HOW THE SYSTEM WORKS:")
print("="*80)
print("""
1. wp_terms/wp_term_taxonomy table:
   - Stores vehicle hierarchy (makes/models) as taxonomy
   - Products are tagged with vehicle terms
   
2. wp_sku_vin_mapping table:
   - More detailed VIN-based mapping
   - Maps specific SKUs to specific VIN patterns
   - Includes year ranges and variant details
   
3. Your theme can use EITHER approach:
   - Query by taxonomy (wp_term_relationships)
   - Query by VIN pattern (wp_sku_vin_mapping)
   
The VIN mapping is more precise for exact vehicle identification,
while taxonomy is better for browsing by make/model.
""")
