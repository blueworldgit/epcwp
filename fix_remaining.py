"""
Fix remaining products that still don't have _sku in postmeta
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
print("FINDING REMAINING PRODUCTS WITHOUT _sku")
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
print(f"\nFound {len(products)} products still without _sku\n")

if not products:
    print("All products have _sku! Nothing to fix.")
    cursor.close()
    connection.close()
    exit()

# Show first 20
print("Sample (first 20):")
for prod in products[:20]:
    sku = extract_sku_from_slug(prod['post_name'])
    print(f"  ID {prod['ID']:6d}: {prod['post_name'][:50]:50s} -> SKU: {sku}")

# Fix them
print(f"\nFixing {len(products)} products...")

fixed = 0
for prod in products:
    sku = extract_sku_from_slug(prod['post_name'])
    if sku:
        try:
            # Delete any existing empty _sku entries first
            cursor.execute("""
                DELETE FROM wp_postmeta 
                WHERE post_id = %s AND meta_key = '_sku'
            """, (prod['ID'],))
            
            # Insert new _sku
            cursor.execute("""
                INSERT INTO wp_postmeta (post_id, meta_key, meta_value)
                VALUES (%s, '_sku', %s)
            """, (prod['ID'], sku))
            
            fixed += 1
            
            if fixed % 100 == 0:
                print(f"  Fixed {fixed}/{len(products)}...")
                connection.commit()
        except Exception as e:
            print(f"  Error fixing {prod['ID']}: {e}")

connection.commit()
cursor.close()
connection.close()

print(f"\n{'='*80}")
print(f"COMPLETE: Fixed {fixed} products")
print(f"{'='*80}")
print("\nNow go to WooCommerce -> Status -> Tools")
print("Run: 'Regenerate product lookup table'")
print(f"{'='*80}")
