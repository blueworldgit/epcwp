"""
Check specific product SKU status
"""
import mysql.connector

DB_CONFIG = {
    'host': 'localhost',
    'database': 'maximport',
    'user': 'root',
    'password': ''
}

product_id = 224471

connection = mysql.connector.connect(**DB_CONFIG)
cursor = connection.cursor(dictionary=True)

print("=" * 80)
print(f"CHECKING PRODUCT ID: {product_id}")
print("=" * 80)

# Check wp_posts
cursor.execute("SELECT * FROM wp_posts WHERE ID = %s", (product_id,))
post = cursor.fetchone()

if post:
    print(f"\nProduct: {post['post_title']}")
    print(f"Slug: {post['post_name']}")
    print(f"Status: {post['post_status']}")
    print(f"Type: {post['post_type']}")
else:
    print(f"\nProduct {product_id} NOT FOUND in wp_posts")
    cursor.close()
    connection.close()
    exit()

# Check for _sku in postmeta
cursor.execute("""
    SELECT meta_value FROM wp_postmeta 
    WHERE post_id = %s AND meta_key = '_sku'
""", (product_id,))
sku_meta = cursor.fetchone()

print(f"\n_sku in wp_postmeta: {sku_meta['meta_value'] if sku_meta else 'NOT FOUND'}")

# Check lookup table
cursor.execute("""
    SELECT sku FROM wp_wc_product_meta_lookup 
    WHERE product_id = %s
""", (product_id,))
lookup = cursor.fetchone()

print(f"SKU in lookup table: {lookup['sku'] if lookup else 'NOT FOUND'}")

# Check if this product was in our sync list
print(f"\nSlug analysis: {post['post_name']}")

# Try to extract SKU from slug
import re
slug = post['post_name']

match = re.search(r'-([cCbB]\d+)$', slug)
if match:
    extracted = match.group(1).upper()
    print(f"  Can extract SKU: {extracted}")
else:
    match = re.search(r'-(\d+(?:-\d+)+)$', slug)
    if match:
        extracted = match.group(1)
        print(f"  Can extract SKU: {extracted}")
    else:
        match = re.search(r'-(\d+)$', slug)
        if match:
            extracted = match.group(1)
            print(f"  Can extract SKU: {extracted}")
        else:
            print(f"  Cannot extract SKU from slug pattern")

# Check all meta for this product
print(f"\nAll meta keys for product {product_id}:")
cursor.execute("""
    SELECT meta_key, meta_value 
    FROM wp_postmeta 
    WHERE post_id = %s 
    ORDER BY meta_key
    LIMIT 30
""", (product_id,))

for meta in cursor.fetchall():
    value = str(meta['meta_value'])[:100]
    print(f"  {meta['meta_key']}: {value}")

cursor.close()
connection.close()

print("\n" + "=" * 80)
