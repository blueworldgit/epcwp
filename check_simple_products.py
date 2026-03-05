"""Find simple products without SKU"""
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
print("FINDING SIMPLE PRODUCTS WITHOUT SKU")
print("="*80)

# Find products without SKU in postmeta
cursor.execute("""
    SELECT p.ID, p.post_title, p.post_name, p.post_type
    FROM wp_posts p
    WHERE p.post_type = 'product'
    AND p.post_status = 'publish'
    AND NOT EXISTS (
        SELECT 1 FROM wp_postmeta pm 
        WHERE pm.post_id = p.ID 
        AND pm.meta_key = '_sku'
    )
    ORDER BY p.ID
    LIMIT 20
""")

products = cursor.fetchall()
print(f"\nFound {len(products)} published products without _sku in wp_postmeta")

if products:
    print("\nFirst 10 products:")
    for p in products[:10]:
        print(f"\n  ID: {p['ID']}")
        print(f"  Title: {p['post_title']}")
        print(f"  Slug: {p['post_name']}")
        
        # Check if has variations
        cursor.execute("""
            SELECT COUNT(*) as count
            FROM wp_posts
            WHERE post_parent = %s AND post_type = 'product_variation'
        """, (p['ID'],))
        var_count = cursor.fetchone()['count']
        if var_count > 0:
            print(f"  Type: VARIABLE ({var_count} variations)")
        else:
            print(f"  Type: SIMPLE")

# Count how many are simple vs variable
cursor.execute("""
    SELECT 
        SUM(CASE WHEN has_variations = 0 THEN 1 ELSE 0 END) as simple_count,
        SUM(CASE WHEN has_variations = 1 THEN 1 ELSE 0 END) as variable_count
    FROM (
        SELECT p.ID,
            CASE WHEN EXISTS(
                SELECT 1 FROM wp_posts pv 
                WHERE pv.post_parent = p.ID 
                AND pv.post_type = 'product_variation'
            ) THEN 1 ELSE 0 END as has_variations
        FROM wp_posts p
        WHERE p.post_type = 'product'
        AND p.post_status = 'publish'
        AND NOT EXISTS (
            SELECT 1 FROM wp_postmeta pm 
            WHERE pm.post_id = p.ID 
            AND pm.meta_key = '_sku'
        )
    ) as product_types
""")

counts = cursor.fetchone()
print(f"\n" + "="*80)
print(f"Summary:")
print(f"  Simple products without SKU: {counts['simple_count']}")
print(f"  Variable products without SKU: {counts['variable_count']}")
print("="*80)
print("\nNote: Variable products don't need parent SKU - only variations need SKUs")

cursor.close()
connection.close()
