import mysql.connector
from mysql.connector import Error
import re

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

def extract_sku_from_postname(post_name):
    """
    Try to extract SKU from post_name
    Looks for patterns like:
    - c00017370 (at the end)
    - 6948-7 (numeric pattern at the end)
    """
    if not post_name:
        return None
    
    # Pattern 1: C followed by numbers (like c00017370)
    match = re.search(r'-([cC]\d+)$', post_name)
    if match:
        return match.group(1).upper()
    
    # Pattern 2: Just numbers at the end (like 6948-7)
    match = re.search(r'-(\d+(?:-\d+)+)$', post_name)
    if match:
        return match.group(1)
    
    # Pattern 3: Numbers at the end
    match = re.search(r'-(\d+)$', post_name)
    if match:
        return match.group(1)
    
    return None

def analyze_products(connection):
    """Find all products missing SKU"""
    print("\n" + "=" * 80)
    print("ANALYZING PRODUCTS")
    print("=" * 80)
    
    cursor = connection.cursor(dictionary=True)
    
    # Get all products
    cursor.execute("""
        SELECT p.ID, p.post_title, p.post_name
        FROM wp_posts p
        WHERE p.post_type = 'product'
        AND p.post_status = 'publish'
        AND NOT EXISTS (
            SELECT 1 FROM wp_postmeta pm 
            WHERE pm.post_id = p.ID 
            AND pm.meta_key = '_sku'
        )
        ORDER BY p.ID
    """)
    
    products = cursor.fetchall()
    cursor.close()
    
    print(f"\nFound {len(products)} products without _sku meta key")
    
    # Analyze patterns
    extractable = []
    not_extractable = []
    
    for prod in products:
        extracted_sku = extract_sku_from_postname(prod['post_name'])
        if extracted_sku:
            extractable.append({
                'id': prod['ID'],
                'title': prod['post_title'],
                'post_name': prod['post_name'],
                'sku': extracted_sku
            })
        else:
            not_extractable.append(prod)
    
    print(f"\n✓ Can extract SKU from post_name: {len(extractable)} products")
    print(f"✗ Cannot extract SKU automatically: {len(not_extractable)} products")
    
    # Show samples
    if extractable:
        print("\nSample of extractable SKUs (first 20):")
        for prod in extractable[:20]:
            print(f"  ID {prod['id']:6d}: {prod['post_name'][:50]:50s} → SKU: {prod['sku']}")
    
    if not_extractable:
        print("\nSample of non-extractable (first 20):")
        for prod in not_extractable[:20]:
            print(f"  ID {prod['ID']:6d}: {prod['post_name'][:60]}")
    
    return extractable, not_extractable

def fix_products(connection, products_to_fix, dry_run=True):
    """Insert missing _sku meta keys"""
    if not products_to_fix:
        print("\nNo products to fix!")
        return
    
    print("\n" + "=" * 80)
    if dry_run:
        print("DRY RUN MODE - No changes will be made")
    else:
        print("FIXING PRODUCTS - Writing to database")
    print("=" * 80)
    
    cursor = connection.cursor()
    fixed_count = 0
    
    for prod in products_to_fix:
        if dry_run:
            print(f"Would insert: post_id={prod['id']}, meta_key='_sku', meta_value='{prod['sku']}'")
        else:
            try:
                # Insert _sku into wp_postmeta
                cursor.execute("""
                    INSERT INTO wp_postmeta (post_id, meta_key, meta_value)
                    VALUES (%s, '_sku', %s)
                """, (prod['id'], prod['sku']))
                
                # Update wp_wc_product_meta_lookup
                cursor.execute("""
                    UPDATE wp_wc_product_meta_lookup
                    SET sku = %s
                    WHERE product_id = %s
                """, (prod['sku'], prod['id']))
                
                fixed_count += 1
                
                if fixed_count % 100 == 0:
                    print(f"  Fixed {fixed_count} products...")
                    
            except Error as e:
                print(f"✗ Error fixing product {prod['id']}: {e}")
    
    if not dry_run:
        connection.commit()
        print(f"\n✓ Successfully fixed {fixed_count} products!")
        print("  - Added _sku to wp_postmeta")
        print("  - Updated wp_wc_product_meta_lookup")
    else:
        print(f"\n✓ Would fix {len(products_to_fix)} products")
        print("\nRun with dry_run=False to apply changes")
    
    cursor.close()

def main():
    print("=" * 80)
    print("WooCommerce SKU Fixer")
    print("=" * 80)
    
    connection = connect_db()
    if not connection:
        return
    
    try:
        # Analyze products
        extractable, not_extractable = analyze_products(connection)
        
        if extractable:
            # Run in dry-run mode first
            fix_products(connection, extractable, dry_run=True)
            
            # Ask for confirmation
            print("\n" + "=" * 80)
            print("Ready to apply fixes?")
            print("=" * 80)
            response = input("\nType 'YES' to apply fixes, anything else to cancel: ")
            
            if response.strip().upper() == 'YES':
                fix_products(connection, extractable, dry_run=False)
            else:
                print("\n✗ Cancelled - no changes made")
        
        # Report on non-extractable products
        if not_extractable:
            print("\n" + "=" * 80)
            print("PRODUCTS THAT NEED MANUAL ATTENTION")
            print("=" * 80)
            print(f"\n{len(not_extractable)} products could not have SKU automatically extracted.")
            print("These will need to be fixed manually or with additional logic.")
            
    finally:
        if connection and connection.is_connected():
            connection.close()
            print("\n✓ Database connection closed")

if __name__ == "__main__":
    main()
