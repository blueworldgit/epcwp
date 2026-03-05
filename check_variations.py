"""Check product variations"""
import mysql.connector

product_id = 224469

DB_CONFIG = {
    'host': 'localhost',
    'database': 'maximport',
    'user': 'root',
    'password': ''
}

connection = mysql.connector.connect(**DB_CONFIG)
cursor = connection.cursor(dictionary=True)

print(f"Checking variations for product {product_id}")
print("="*80)

# Check if it's a variable product
cursor.execute("""
    SELECT post_type
    FROM wp_posts 
    WHERE ID = %s
""", (product_id,))
product_type = cursor.fetchone()
print(f"Product type: {product_type['post_type']}")

# Check for variations (child products)
cursor.execute("""
    SELECT ID, post_title, post_name, post_status
    FROM wp_posts 
    WHERE post_parent = %s 
    AND post_type = 'product_variation'
    ORDER BY ID
""", (product_id,))

variations = cursor.fetchall()
print(f"\nFound {len(variations)} variations:")

if variations:
    for var in variations:
        print(f"\n  Variation ID: {var['ID']}")
        print(f"  Title: {var['post_title']}")
        print(f"  Status: {var['post_status']}")
        
        # Check if variation has SKU
        cursor.execute("""
            SELECT meta_value
            FROM wp_postmeta
            WHERE post_id = %s AND meta_key = '_sku'
        """, (var['ID'],))
        var_sku = cursor.fetchone()
        print(f"  Variation SKU: {var_sku['meta_value'] if var_sku else 'NONE'}")
else:
    print("  No variations found - this is a simple product")

cursor.close()
connection.close()

print("\n" + "="*80)
print("IMPORTANT: For variable products, SKU must be on variations!")
print("The parent product SKU won't show in admin for variable products.")
print("="*80)
