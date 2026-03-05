"""
System Status Overview
Quick check of SKU and vehicle mapping status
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
print("SYSTEM STATUS OVERVIEW")
print("="*80)

# 1. Products with SKUs (excluding variations)
cursor.execute("""
    SELECT COUNT(DISTINCT pm.post_id) as count
    FROM wp_postmeta pm
    JOIN wp_posts p ON pm.post_id = p.ID
    WHERE pm.meta_key = '_sku' 
    AND pm.meta_value != ''
    AND p.post_type = 'product'
    AND p.post_status = 'publish'
""")
products_with_sku = cursor.fetchone()['count']

cursor.execute("""
    SELECT COUNT(*) as count
    FROM wp_posts
    WHERE post_type = 'product' AND post_status = 'publish'
""")
total_products = cursor.fetchone()['count']

print(f"\n📦 PRODUCTS (excluding variations)")
print(f"  Total published products: {total_products:,}")
print(f"  Products with SKU: {products_with_sku:,}")
print(f"  Missing SKU: {total_products - products_with_sku:,}")

if products_with_sku == total_products:
    print("  ✅ All products have SKUs!")
elif products_with_sku > 0:
    percent = (products_with_sku / total_products * 100)
    print(f"  ⚠️  {percent:.1f}% coverage")
else:
    print("  ❌ No products have SKUs")

# 2. VIN Mapping
cursor.execute("SELECT COUNT(*) as count FROM wp_sku_vin_mapping")
vin_mappings = cursor.fetchone()['count']

cursor.execute("SELECT COUNT(DISTINCT vin) as count FROM wp_sku_vin_mapping")
unique_vins = cursor.fetchone()['count']

cursor.execute("SELECT COUNT(DISTINCT sku) as count FROM wp_sku_vin_mapping")
unique_skus_in_vin = cursor.fetchone()['count']

print(f"\n🚗 VEHICLE COMPATIBILITY (wp_sku_vin_mapping)")
print(f"  Total mappings: {vin_mappings:,}")
print(f"  Unique vehicles (VINs): {unique_vins}")
print(f"  Unique SKUs mapped: {unique_skus_in_vin:,}")
print(f"  Avg mappings per SKU: {vin_mappings/unique_skus_in_vin:.1f}")

# Top vehicles
cursor.execute("""
    SELECT vehicle_name, COUNT(*) as count
    FROM wp_sku_vin_mapping
    GROUP BY vehicle_name
    ORDER BY count DESC
    LIMIT 5
""")
top_vehicles = cursor.fetchall()
print(f"\n  Top 5 vehicles by part count:")
for v in top_vehicles:
    print(f"    - {v['vehicle_name']:40s} {v['count']:>4,} parts")

# 3. Taxonomy
cursor.execute("""
    SELECT COUNT(*) as count
    FROM wp_term_taxonomy
    WHERE taxonomy = 'vehicles'
""")
vehicle_terms = cursor.fetchone()['count']

cursor.execute("""
    SELECT t.name, tt.count
    FROM wp_terms t
    JOIN wp_term_taxonomy tt ON t.term_id = tt.term_id
    WHERE tt.taxonomy = 'vehicles'
    AND tt.count > 0
    ORDER BY tt.count DESC
""")
active_terms = cursor.fetchall()

print(f"\n🏷️  TAXONOMY (vehicles)")
print(f"  Total vehicle terms: {vehicle_terms}")
print(f"  Terms with products: {len(active_terms)}")

if active_terms:
    print(f"\n  Active terms:")
    for term in active_terms[:5]:
        print(f"    - {term['name']:40s} {term['count']:>4,} products")
    if len(active_terms) > 5:
        print(f"    ... and {len(active_terms)-5} more")
else:
    print(f"  ⚠️  No products assigned to vehicle terms")
    print(f"     Run sync_vehicles_taxonomy.py to sync from VIN mapping")

# 4. Table Health
cursor.execute("SHOW CREATE TABLE wp_postmeta")
create_table = cursor.fetchone()['Create Table']
has_auto_increment = 'AUTO_INCREMENT' in create_table

cursor.execute("SELECT MAX(meta_id) as max_id FROM wp_postmeta")
max_meta_id = cursor.fetchone()['max_id']

print(f"\n🔧 TABLE HEALTH (wp_postmeta)")
print(f"  Max meta_id: {max_meta_id:,}")
print(f"  AUTO_INCREMENT: {'✅ Present' if has_auto_increment else '❌ Missing'}")

# Check for duplicates
cursor.execute("""
    SELECT meta_id, COUNT(*) as count
    FROM wp_postmeta
    GROUP BY meta_id
    HAVING COUNT(*) > 1
    LIMIT 1
""")
has_duplicates = cursor.fetchone() is not None

cursor.execute("SELECT COUNT(*) as count FROM wp_postmeta WHERE meta_id = 0")
has_zero_id = cursor.fetchone()['count'] > 0

if has_duplicates:
    print(f"  ⚠️  Duplicate meta_id found - run fix_duplicates.py")
elif has_zero_id:
    print(f"  ⚠️  meta_id = 0 found - run fix_duplicates.py")
elif has_auto_increment:
    print(f"  ✅ Table structure healthy")
else:
    print(f"  ⚠️  Missing AUTO_INCREMENT - run repair_table.py")

# 5. Variations
cursor.execute("""
    SELECT COUNT(*) as count
    FROM wp_posts
    WHERE post_type = 'product_variation'
    AND post_status = 'publish'
""")
total_variations = cursor.fetchone()['count']

cursor.execute("""
    SELECT COUNT(DISTINCT post_id) as count
    FROM wp_postmeta pm
    JOIN wp_posts p ON pm.post_id = p.ID
    WHERE pm.meta_key = '_sku'
    AND pm.meta_value != ''
    AND p.post_type = 'product_variation'
""")
variations_with_sku = cursor.fetchone()['count']

print(f"\n🔀 VARIATIONS")
print(f"  Total variations: {total_variations:,}")
print(f"  Variations with SKU: {variations_with_sku:,}")

cursor.close()
connection.close()

print("\n" + "="*80)
print("QUICK COMMANDS")
print("="*80)
print(r"""
Sync missing SKUs:
  .\.venv\Scripts\python.exe sync_skus_auto.py

Update vehicle mappings:
  .\.venv\Scripts\python.exe update_vehicle_mappings.py vehicles.json

Sync taxonomy:
  .\.venv\Scripts\python.exe sync_vehicles_taxonomy.py

Check specific product:
  .\.venv\Scripts\python.exe check_specific.py <product_id>

Analyze vehicles:
  .\.venv\Scripts\python.exe analyze_vehicle_mapping.py
""")

print("="*80)
