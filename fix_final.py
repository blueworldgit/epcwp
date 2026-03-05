"""
Fix remaining products - Force auto increment properly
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
    """Extract SKU from product slug"""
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

print("=" * 80)
print("FIX REMAINING PRODUCTS - PROPER METHOD")
print("=" * 80)

# Find products that STILL don't have _sku
cursor.execute("""
    SELECT p.ID, p.post_name, p.post_title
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
print(f"\nFound {len(products)} products without _sku\n")

if not products:
    print("All products have _sku!")
    cursor.close()
    connection.close()
    exit()

# Show sample
print("Sample (first 10):")
for prod in products[:10]:
    sku = extract_sku_from_slug(prod['post_name'])
    print(f"  ID {prod['ID']:6d}: SKU {sku}")

print(f"\nFixing {len(products)} products using proper INSERT with NULL meta_id...")

fixed = 0
errors = 0

# Process in smaller batches
for i, prod in enumerate(products):
    sku = extract_sku_from_slug(prod['post_name'])
    if sku:
        try:
            # Don't specify meta_id at all - let AUTO_INCREMENT do its job
            cursor.execute("""
                INSERT INTO wp_postmeta (post_id, meta_key, meta_value)
                VALUES (%s, '_sku', %s)
            """, (prod['ID'], sku))
            
            fixed += 1
            
            if (i + 1) % 500 == 0:
                print(f"  Progress: {i+1}/{len(products)} (Fixed: {fixed}, Errors: {errors})")
                connection.commit()
        except Exception as e:
            errors += 1
            if errors <= 5:  # Only show first 5 errors
                print(f"  Error {prod['ID']}: {str(e)[:80]}")

connection.commit()

print(f"\n{'='*80}")
print(f"COMPLETE:")
print(f"  Fixed: {fixed}")
print(f"  Errors: {errors}")
print(f"{'='*80}")

# Verify one of them
if products:
    test_id = products[0]['ID']
    cursor.execute("""
        SELECT meta_value FROM wp_postmeta 
        WHERE post_id = %s AND meta_key = '_sku'
    """, (test_id,))
    result = cursor.fetchone()
    print(f"\nVerification check on product {test_id}:")
    print(f"  _sku value: {result['meta_value'] if result else 'STILL NOT FOUND'}")

cursor.close()
connection.close()

print(f"\n{'='*80}")
print("NEXT STEP:")
print("Go to WooCommerce -> Status -> Tools")
print("Run: 'Regenerate product lookup table'")
print(f"{'='*80}")
