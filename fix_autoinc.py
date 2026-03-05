"""
Fix AUTO_INCREMENT on wp_postmeta table and then insert SKUs
"""
import mysql.connector
import re

DB_CONFIG = {
    'host': 'localhost',
    'database': 'maximport',
    'user': 'root',
    'password': ''
}

def extract_sku_from_slug(slug):
    if not slug:
        return None
    match = re.search(r'-([cCbB]\d+)$', slug)
    if match:
        return match.group(1).upper()
    match = re.search(r'-(\d+(?:-\d+)+)$', slug)
    if match:
        return match.group(1)
    match = re.search(r'-(\d+)$', slug)
    if match:
        return match.group(1)
    return None

connection = mysql.connector.connect(**DB_CONFIG)
cursor = connection.cursor(dictionary=True)

print("="*80)
print("FIX AUTO_INCREMENT AND INSERT SKUs")
print("="*80)

# Step 1: Get current max meta_id
cursor.execute("SELECT MAX(meta_id) as max_id FROM wp_postmeta")
max_id = cursor.fetchone()['max_id']
print(f"\nCurrent max meta_id: {max_id}")

# Step 2: Set AUTO_INCREMENT to max_id + 1
new_auto_inc = (max_id or 0) + 1
print(f"Setting AUTO_INCREMENT to: {new_auto_inc}")
cursor.execute(f"ALTER TABLE wp_postmeta AUTO_INCREMENT = {new_auto_inc}")
connection.commit()
print("✓ AUTO_INCREMENT fixed")

# Step 3: Get products without _sku
print("\nFinding products without _sku...")
cursor.execute("""
    SELECT p.ID, p.post_name
    FROM wp_posts p
    WHERE p.post_type IN ('product', 'product_variation')
    AND p.post_status = 'publish'
    AND NOT EXISTS (
        SELECT 1 FROM wp_postmeta pm 
        WHERE pm.post_id = p.ID 
        AND pm.meta_key = '_sku'
    )
    ORDER BY p.ID
""")

products = cursor.fetchall()
print(f"Found {len(products)} products")

if not products:
    print("All products have _sku!")
    cursor.close()
    connection.close()
    exit()

# Step 4: Insert SKUs
print(f"\nInserting SKUs for {len(products)} products...")

fixed = 0
errors = 0

for i, prod in enumerate(products):
    sku = extract_sku_from_slug(prod['post_name'])
    if sku:
        try:
            cursor.execute("""
                INSERT INTO wp_postmeta (post_id, meta_key, meta_value)
                VALUES (%s, '_sku', %s)
            """, (prod['ID'], sku))
            fixed += 1
            
            if (i + 1) % 500 == 0:
                connection.commit()
                print(f"  {i+1}/{len(products)} (Fixed: {fixed}, Errors: {errors})")
        except Exception as e:
            errors += 1
            if errors <= 3:
                print(f"  Error {prod['ID']}: {e}")

connection.commit()

print(f"\n{'='*80}")
print(f"COMPLETE: Fixed {fixed}, Errors {errors}")
print(f"{'='*80}")

# Verify
cursor.execute("""
    SELECT meta_value FROM wp_postmeta 
    WHERE post_id = 224471 AND meta_key = '_sku'
""")
result = cursor.fetchone()
print(f"\nVerification - Product 224471 _sku: {result['meta_value'] if result else 'NOT FOUND'}")

cursor.close()
connection.close()

print("\n" + "="*80)
print("NOW: Go to WooCommerce -> Status -> Tools")
print("Run: 'Regenerate product lookup table'")
print("="*80)
