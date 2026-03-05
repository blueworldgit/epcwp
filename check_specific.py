"""Check specific product"""
import mysql.connector
import sys

product_id = 224469  # Can pass as argument if needed
if len(sys.argv) > 1:
    product_id = int(sys.argv[1])

DB_CONFIG = {
    'host': 'localhost',
    'database': 'maximport',
    'user': 'root',
    'password': ''
}

connection = mysql.connector.connect(**DB_CONFIG)
cursor = connection.cursor(dictionary=True)

print("="*80)
print(f"CHECKING PRODUCT ID: {product_id}")
print("="*80)

# Get product details
cursor.execute("""
    SELECT post_title, post_name, post_status, post_type 
    FROM wp_posts 
    WHERE ID = %s
""", (product_id,))

product = cursor.fetchone()
if not product:
    print(f"Product {product_id} not found!")
    exit()

print(f"\nProduct: {product['post_title']}")
print(f"Slug: {product['post_name']}")
print(f"Status: {product['post_status']}")
print(f"Type: {product['post_type']}")

# Check _sku in postmeta
cursor.execute("""
    SELECT meta_value 
    FROM wp_postmeta 
    WHERE post_id = %s AND meta_key = '_sku'
""", (product_id,))

sku_result = cursor.fetchone()
print(f"\n_sku in wp_postmeta: {sku_result['meta_value'] if sku_result else 'NOT FOUND'}")

# Check lookup table
cursor.execute("""
    SELECT sku 
    FROM wp_wc_product_meta_lookup 
    WHERE product_id = %s
""", (product_id,))

lookup_result = cursor.fetchone()
print(f"SKU in lookup table: {lookup_result['sku'] if lookup_result else 'NOT FOUND'}")

# Check if lookup table row exists at all
cursor.execute("""
    SELECT * 
    FROM wp_wc_product_meta_lookup 
    WHERE product_id = %s
""", (product_id,))

lookup_row = cursor.fetchone()
if lookup_row:
    print(f"\nLookup table entry exists:")
    print(f"  SKU: {lookup_row['sku']}")
    print(f"  Stock: {lookup_row['stock_quantity']}")
    print(f"  Stock status: {lookup_row['stock_status']}")
else:
    print(f"\n⚠️ NO ENTRY in wp_wc_product_meta_lookup for product {product_id}")
    print("This is why SKU doesn't show in admin!")

# All meta keys
cursor.execute("""
    SELECT meta_key, LEFT(meta_value, 100) as meta_value
    FROM wp_postmeta 
    WHERE post_id = %s
    ORDER BY meta_key
""", (product_id,))

all_meta = cursor.fetchall()
print(f"\nAll meta keys for product {product_id}:")
for meta in all_meta:
    print(f"  {meta['meta_key']}: {meta['meta_value']}")

cursor.close()
connection.close()

print("\n" + "="*80)
