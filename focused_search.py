"""
Focused search for SKU B00004151 in key tables
"""
import mysql.connector
from mysql.connector import Error

DB_CONFIG = {
    'host': 'localhost',
    'database': 'maximport',
    'user': 'root',
    'password': ''
}

def main():
    connection = mysql.connector.connect(**DB_CONFIG)
    cursor = connection.cursor(dictionary=True)
    
    sku = "B00004151"
    product_id = 224476
    
    print("="*80)
    print(f"SEARCHING FOR SKU: {sku} (Product ID: {product_id})")
    print("="*80)
    
    # 1. Check post_name/slug
    print("\n1. Checking wp_posts...")
    cursor.execute("""
        SELECT ID, post_title, post_name, post_excerpt 
        FROM wp_posts 
        WHERE ID = %s OR post_name LIKE %s OR post_excerpt LIKE %s
    """, (product_id, f'%{sku}%', f'%{sku}%'))
    results = cursor.fetchall()
    if results:
        for row in results:
            print(f"  ID: {row['ID']}")
            print(f"  Title: {row['post_title']}")
            print(f"  Slug: {row['post_name']}")
            print(f"  Excerpt: {row['post_excerpt']}")
    else:
        print("  Not found in wp_posts")
    
    # 2. Check postmeta
    print("\n2. Checking wp_postmeta...")
    cursor.execute("""
        SELECT meta_key, meta_value 
        FROM wp_postmeta 
        WHERE post_id = %s AND meta_value LIKE %s
    """, (product_id, f'%{sku}%'))
    results = cursor.fetchall()
    if results:
        for row in results:
            print(f"  {row['meta_key']}: {row['meta_value']}")
    else:
        print("  SKU not found in postmeta for this product")
    
    # 3. Check SKU VIN mapping table
    print("\n3. Checking wp_sku_vin_mapping...")
    cursor.execute("""
        SELECT * FROM wp_sku_vin_mapping 
        WHERE sku LIKE %s LIMIT 5
    """, (f'%{sku}%',))
    results = cursor.fetchall()
    if results:
        for row in results:
            print(f"  SKU: {row['sku']}, VIN: {row['vin']}, Vehicle: {row['vehicle_name']}")
    else:
        print("  Not found in wp_sku_vin_mapping")
    
    # 4. Check wp_options for serialized data
    print("\n4. Checking wp_options...")
    cursor.execute("""
        SELECT option_name, LEFT(option_value, 200) as value_preview
        FROM wp_options 
        WHERE option_value LIKE %s
        LIMIT 10
    """, (f'%{sku}%',))
    results = cursor.fetchall()
    if results:
        for row in results:
            print(f"  {row['option_name']}: {row['value_preview']}")
    else:
        print("  Not found in wp_options")
    
    # 5. Check if there's a custom product_sku table or similar
    print("\n5. Getting all tables with 'sku' or 'product' in name...")
    cursor.execute("SHOW TABLES")
    all_tables = [list(t.values())[0] for t in cursor.fetchall()]
    
    sku_tables = [t for t in all_tables if 'sku' in t.lower() or 'product' in t.lower()]
    print(f"  Found {len(sku_tables)} tables: {', '.join(sku_tables)}")
    
    # Search each one
    for table in sku_tables:
        try:
            cursor.execute(f"SELECT * FROM {table} WHERE CONCAT_WS('|', *) LIKE %s LIMIT 1", (f'%{sku}%',))
            if cursor.rowcount > 0:
                print(f"\n  *** FOUND IN {table} ***")
                result = cursor.fetchone()
                for key, val in result.items():
                    print(f"    {key}: {val}")
        except:
            # Try column by column
            try:
                cursor.execute(f"DESCRIBE {table}")
                columns = [col['Field'] for col in cursor.fetchall()]
                for col in columns:
                    cursor.execute(f"SELECT * FROM {table} WHERE `{col}` LIKE %s LIMIT 1", (f'%{sku}%',))
                    if cursor.rowcount > 0:
                        print(f"\n  *** FOUND IN {table}.{col} ***")
                        result = cursor.fetchone()
                        for key, val in result.items():
                            print(f"    {key}: {str(val)[:100]}")
                        break
            except Exception as e:
                pass
    
    # 6. Final check - look at actual product data via a direct query
    print("\n6. Complete product data for ID 224476:")
    cursor.execute("""
        SELECT p.*, 
               GROUP_CONCAT(CONCAT(pm.meta_key, '=', LEFT(pm.meta_value, 50)) SEPARATOR ' | ') as meta
        FROM wp_posts p
        LEFT JOIN wp_postmeta pm ON p.ID = pm.post_id
        WHERE p.ID = %s
        GROUP BY p.ID
    """, (product_id,))
    result = cursor.fetchone()
    if result:
        print(f"  Title: {result['post_title']}")
        print(f"  Name: {result['post_name']}")
        print(f"  Meta summary: {result['meta'][:500]}...")
    
    cursor.close()
    connection.close()
    
    print("\n" + "="*80)
    print("CONCLUSION:")
    print("If SKU is not found anywhere but API returns it, there must be:")
    print("1. A plugin intercepting API requests")
    print("2. A custom WooCommerce filter modifying product data")
    print("3. An external cache or data source")
    print("="*80)

if __name__ == "__main__":
    main()
