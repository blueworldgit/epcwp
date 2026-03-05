"""
Fast SKU Sync Tool - Optimized batch version
Uses bulk database operations for maximum speed
"""
import mysql.connector
from mysql.connector import Error
import re
import logging

# Database configuration
DB_CONFIG = {
    'host': 'localhost',
    'database': 'maximport',
    'user': 'root',
    'password': ''
}

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('sku_sync_fast.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

def connect_db():
    """Create database connection"""
    try:
        connection = mysql.connector.connect(**DB_CONFIG)
        if connection.is_connected():
            logger.info("Connected to database")
            return connection
    except Error as e:
        logger.error(f"Error connecting to MySQL: {e}")
        return None

def extract_sku_from_slug(slug):
    """Extract SKU from product slug"""
    if not slug:
        return None
    
    # Pattern 1: C or B followed by numbers at the end
    match = re.search(r'-([cCbB]\d+)$', slug)
    if match:
        return match.group(1).upper()
    
    # Pattern 2: Numbers with hyphens at the end (6948-7)
    match = re.search(r'-(\d+(?:-\d+)+)$', slug)
    if match:
        return match.group(1)
    
    # Pattern 3: Just numbers at the end
    match = re.search(r'-(\d+)$', slug)
    if match:
        return match.group(1)
    
    return None

def fast_sync_skus(connection, dry_run=True):
    """Ultra-fast SKU sync using bulk operations"""
    logger.info("=" * 80)
    logger.info("FAST SKU SYNC TOOL")
    logger.info("=" * 80)
    
    if dry_run:
        logger.info("DRY RUN MODE - No changes will be made\n")
    else:
        logger.info("LIVE MODE - Changes will be written\n")
    
    cursor = connection.cursor(dictionary=True)
    
    # Get all products without SKU in one query
    logger.info("Fetching products without SKU...")
    cursor.execute("""
        SELECT p.ID, p.post_name
        FROM wp_posts p
        WHERE p.post_type IN ('product', 'product_variation')
        AND p.post_status = 'publish'
        AND NOT EXISTS (
            SELECT 1 FROM wp_postmeta pm 
            WHERE pm.post_id = p.ID 
            AND pm.meta_key = '_sku'
            AND pm.meta_value IS NOT NULL
            AND pm.meta_value != ''
        )
    """)
    
    products = cursor.fetchall()
    logger.info(f"Found {len(products)} products without _sku\n")
    
    # Extract SKUs from slugs
    logger.info("Extracting SKUs from slugs...")
    products_with_sku = []
    
    for product in products:
        sku = extract_sku_from_slug(product['post_name'])
        if sku:
            products_with_sku.append({
                'id': product['ID'],
                'sku': sku
            })
    
    logger.info(f"Can extract SKU for {len(products_with_sku)} products\n")
    
    if not products_with_sku:
        logger.info("No products to fix!")
        cursor.close()
        return
    
    # Show sample
    logger.info("Sample products to fix (first 20):")
    for prod in products_with_sku[:20]:
        logger.info(f"  ID {prod['id']:6d} -> SKU: {prod['sku']}")
    
    if dry_run:
        logger.info(f"\nWould fix {len(products_with_sku)} products")
        cursor.close()
        return
    
    # FAST UPDATE: Use batch operations
    logger.info(f"\nUpdating {len(products_with_sku)} products in batches...")
    
    # Batch size for bulk inserts
    BATCH_SIZE = 500
    total = len(products_with_sku)
    success_meta = 0
    success_lookup = 0
    
    # Process in batches for wp_postmeta
    logger.info("\n1. Updating wp_postmeta (_sku)...")
    for i in range(0, total, BATCH_SIZE):
        batch = products_with_sku[i:i + BATCH_SIZE]
        
        # Build bulk INSERT
        values = [(prod['id'], '_sku', prod['sku'], prod['sku']) for prod in batch]
        
        insert_query = """
            INSERT INTO wp_postmeta (post_id, meta_key, meta_value)
            VALUES (%s, %s, %s)
            ON DUPLICATE KEY UPDATE meta_value = %s
        """
        
        try:
            cursor.executemany(insert_query, values)
            connection.commit()
            success_meta += len(batch)
            logger.info(f"  Batch {i//BATCH_SIZE + 1}: {len(batch)} products updated (Total: {success_meta}/{total})")
        except Error as e:
            logger.error(f"Error in batch {i//BATCH_SIZE + 1}: {e}")
    
    # Process wp_wc_product_meta_lookup
    logger.info("\n2. Updating wp_wc_product_meta_lookup...")
    for i in range(0, total, BATCH_SIZE):
        batch = products_with_sku[i:i + BATCH_SIZE]
        
        # Build bulk UPDATE
        values = [(prod['sku'], prod['id']) for prod in batch]
        
        update_query = """
            UPDATE wp_wc_product_meta_lookup 
            SET sku = %s 
            WHERE product_id = %s
        """
        
        try:
            cursor.executemany(update_query, values)
            connection.commit()
            updated = cursor.rowcount
            success_lookup += updated
            
            # For products not in lookup table, try inserting
            if updated < len(batch):
                insert_values = [
                    (prod['id'], prod['sku'], 'instock', prod['sku']) 
                    for prod in batch
                ]
                insert_query = """
                    INSERT INTO wp_wc_product_meta_lookup 
                    (product_id, sku, stock_status)
                    VALUES (%s, %s, %s)
                    ON DUPLICATE KEY UPDATE sku = %s
                """
                cursor.executemany(insert_query, insert_values)
                connection.commit()
            
            logger.info(f"  Batch {i//BATCH_SIZE + 1}: {len(batch)} products processed (Total: {i+len(batch)}/{total})")
        except Error as e:
            logger.error(f"Error in lookup batch {i//BATCH_SIZE + 1}: {e}")
    
    cursor.close()
    
    logger.info("\n" + "=" * 80)
    logger.info("SYNC COMPLETE!")
    logger.info("=" * 80)
    logger.info(f"wp_postmeta updates: {success_meta}/{total}")
    logger.info(f"wp_wc_product_meta_lookup updates: processed all {total}")
    logger.info("\n" + "=" * 80)
    logger.info("NEXT STEP:")
    logger.info("Go to: WooCommerce -> Status -> Tools")
    logger.info("Run: 'Regenerate product lookup table'")
    logger.info("This will ensure all caches are properly updated")
    logger.info("=" * 80)

def main():
    """Main entry point"""
    connection = connect_db()
    if not connection:
        return
    
    try:
        # First run in dry-run mode
        fast_sync_skus(connection, dry_run=True)
        
        # Ask for confirmation
        print("\n" + "=" * 80)
        print("Ready to sync SKUs?")
        print("=" * 80)
        print("This will write SKUs to database using fast batch operations")
        response = input("\nType 'YES' to proceed: ")
        
        if response.strip().upper() == 'YES':
            fast_sync_skus(connection, dry_run=False)
        else:
            print("\nCancelled - no changes made")
    finally:
        if connection and connection.is_connected():
            connection.close()
            logger.info("\nDatabase connection closed")

if __name__ == "__main__":
    main()
