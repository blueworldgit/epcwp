import mysql.connector
from mysql.connector import Error
import pandas as pd

# Database configuration
DB_CONFIG = {
    'host': 'localhost',
    'database': 'maximport',
    'user': 'root',
    'password': ''
}

def connect_db():
    """Create database connection"""
    try:
        connection = mysql.connector.connect(**DB_CONFIG)
        if connection.is_connected():
            print(f"✓ Connected to MySQL database: {DB_CONFIG['database']}")
            return connection
    except Error as e:
        print(f"✗ Error connecting to MySQL: {e}")
        return None

def run_query(connection, query, description=""):
    """Execute query and return results"""
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(query)
        results = cursor.fetchall()
        cursor.close()
        return results
    except Error as e:
        print(f"✗ Error executing query ({description}): {e}")
        return None

def main():
    print("=" * 80)
    print("WooCommerce SKU Analysis Tool")
    print("=" * 80)
    
    connection = connect_db()
    if not connection:
        return
    
    try:
        # 1. Check all tables in the database
        print("\n1. LISTING ALL TABLES")
        print("-" * 80)
        tables = run_query(connection, "SHOW TABLES")
        if tables:
            table_names = [list(t.values())[0] for t in tables]
            print(f"Found {len(table_names)} tables:")
            for table in table_names:
                if 'product' in table.lower() or 'post' in table.lower() or 'meta' in table.lower():
                    print(f"  → {table}")
        
        # 2. Check specific product (224476)
        print("\n2. ANALYZING PRODUCT ID: 224476")
        print("-" * 80)
        
        # Check wp_posts
        post_data = run_query(connection, """
            SELECT ID, post_title, post_name, post_excerpt, post_content, post_type, post_status
            FROM wp_posts 
            WHERE ID = 224476
        """, "wp_posts for product 224476")
        
        if post_data:
            print("\nProduct in wp_posts:")
            for key, value in post_data[0].items():
                if value and len(str(value)) < 200:  # Don't print huge content
                    print(f"  {key}: {value}")
        
        # Check wp_postmeta
        meta_data = run_query(connection, """
            SELECT meta_key, meta_value
            FROM wp_postmeta 
            WHERE post_id = 224476
            ORDER BY meta_key
        """, "wp_postmeta for product 224476")
        
        if meta_data:
            print(f"\nProduct meta (showing all {len(meta_data)} entries):")
            sku_related = []
            for meta in meta_data:
                meta_value = str(meta['meta_value'])
                # Look for SKU-like patterns
                if 'c00017370' in meta_value.lower() or 'sku' in meta['meta_key'].lower():
                    sku_related.append(meta)
                    print(f"  ★ {meta['meta_key']}: {meta_value[:100]}")
            
            if not sku_related:
                print("  (No obvious SKU-related meta keys found)")
                print("\n  All meta keys:")
                for meta in meta_data[:20]:  # Show first 20
                    print(f"    {meta['meta_key']}: {str(meta['meta_value'])[:80]}")
        
        # Check wp_wc_product_meta_lookup
        lookup_data = run_query(connection, """
            SELECT *
            FROM wp_wc_product_meta_lookup 
            WHERE product_id = 224476
        """, "wp_wc_product_meta_lookup for product 224476")
        
        if lookup_data:
            print("\nProduct in wp_wc_product_meta_lookup:")
            for key, value in lookup_data[0].items():
                print(f"  {key}: {value}")
        else:
            print("\n✗ Product NOT found in wp_wc_product_meta_lookup")
        
        # 3. Search for the SKU value across all meta
        print("\n3. SEARCHING FOR SKU VALUE 'c00017370' ACROSS ALL POSTMETA")
        print("-" * 80)
        sku_search = run_query(connection, """
            SELECT post_id, meta_key, meta_value
            FROM wp_postmeta 
            WHERE meta_value LIKE '%c00017370%'
        """, "searching for SKU value")
        
        if sku_search:
            print(f"Found {len(sku_search)} matches:")
            for row in sku_search:
                print(f"  Post ID {row['post_id']}: {row['meta_key']} = {row['meta_value']}")
        else:
            print("✗ SKU value not found in wp_postmeta")
        
        # 4. Check if there's a pattern in post_name
        print("\n4. ANALYZING POST_NAME PATTERN FOR ALL PRODUCTS")
        print("-" * 80)
        sample_products = run_query(connection, """
            SELECT ID, post_title, post_name
            FROM wp_posts 
            WHERE post_type = 'product'
            LIMIT 30
        """, "sample products")
        
        if sample_products:
            print(f"Sample of {len(sample_products)} products:")
            for prod in sample_products[:10]:
                print(f"  ID {prod['ID']}: {prod['post_name']}")
        
        # 5. Check all _sku meta keys
        print("\n5. CHECKING ALL PRODUCTS WITH _sku META KEY")
        print("-" * 80)
        sku_meta = run_query(connection, """
            SELECT post_id, meta_value
            FROM wp_postmeta 
            WHERE meta_key = '_sku'
            LIMIT 10
        """, "products with _sku")
        
        if sku_meta:
            print(f"Found {len(sku_meta)} products with _sku:")
            for row in sku_meta:
                print(f"  Post ID {row['post_id']}: {row['meta_value']}")
        else:
            print("✗ NO products have _sku meta key!")
        
        # 6. Check for custom SKU tables
        print("\n6. CHECKING FOR CUSTOM SKU/PRODUCT TABLES")
        print("-" * 80)
        for table in table_names:
            if 'sku' in table.lower() or ('product' in table.lower() and table not in ['wp_posts', 'wp_postmeta', 'wp_wc_product_meta_lookup']):
                print(f"\n  Checking table: {table}")
                sample = run_query(connection, f"SELECT * FROM {table} LIMIT 5")
                if sample and len(sample) > 0:
                    print(f"    Columns: {', '.join(sample[0].keys())}")
        
        # 7. Summary
        print("\n" + "=" * 80)
        print("SUMMARY")
        print("=" * 80)
        print("The script has analyzed:")
        print("  • All tables in the database")
        print("  • Product 224476 specifically")
        print("  • All meta keys for that product")
        print("  • Searched for SKU value 'c00017370'")
        print("  • Checked for existing _sku meta keys")
        print("  • Looked for custom tables")
        
    finally:
        if connection and connection.is_connected():
            connection.close()
            print("\n✓ Database connection closed")

if __name__ == "__main__":
    main()
