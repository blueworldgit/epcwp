"""
Auto SKU Sync Tool - Runs immediately without confirmation
Uses bulk database operations for maximum speed
"""
import mysql.connector
from mysql.connector import Error
import re
import logging
import time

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
        logging.FileHandler('sku_sync_auto.log', encoding='utf-8'),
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

def auto_sync_skus(connection):
    """Auto SKU sync - runs immediately"""
    start_time = time.time()
    
    logger.info("=" * 80)
    logger.info("AUTO SKU SYNC TOOL - STARTING")
    logger.info("=" * 80)
    
    cursor = connection.cursor(dictionary=True)
    
    # Get all products without SKU
    logger.info("\nFetching products without SKU...")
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
    logger.info(f"Found {len(products)} products without _sku")
    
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
    
    logger.info(f"Can extract SKU for {len(products_with_sku)} products")
    
    if not products_with_sku:
        logger.info("\nNo products to fix!")
        cursor.close()
        return
    
    # Show sample
    logger.info("\nSample (first 10):")
    for prod in products_with_sku[:10]:
        logger.info(f"  ID {prod['id']:6d} -> SKU: {prod['sku']}")
    
    # FAST UPDATE: Use batch operations
    logger.info(f"\nUpdating {len(products_with_sku)} products...")
    
    BATCH_SIZE = 500
    total = len(products_with_sku)
    success_meta = 0
    
    # Process wp_postmeta in batches
    logger.info("\n1. Updating wp_postmeta (_sku)...")
    for i in range(0, total, BATCH_SIZE):
        batch = products_with_sku[i:i + BATCH_SIZE]
        
        # Process each product in batch individually (fast enough for 4k products)
        for prod in batch:
            try:
                cursor.execute("""
                    INSERT INTO wp_postmeta (post_id, meta_key, meta_value)
                    VALUES (%s, '_sku', %s)
                    ON DUPLICATE KEY UPDATE meta_value = %s
                """, (prod['id'], prod['sku'], prod['sku']))
                success_meta += 1
            except Error as e:
                logger.error(f"Error for product {prod['id']}: {e}")
        
        connection.commit()
        logger.info(f"  Batch {i//BATCH_SIZE + 1}/{(total-1)//BATCH_SIZE + 1}: {success_meta}/{total} products")

    
    # Process wp_wc_product_meta_lookup
    logger.info("\n2. Updating wp_wc_product_meta_lookup...")
    for i in range(0, total, BATCH_SIZE):
        batch = products_with_sku[i:i + BATCH_SIZE]
        
        for prod in batch:
            try:
                # Try update first
                cursor.execute("""
                    UPDATE wp_wc_product_meta_lookup 
                    SET sku = %s 
                    WHERE product_id = %s
                """, (prod['sku'], prod['id']))
                
                # If no rows updated, insert
                if cursor.rowcount == 0:
                    cursor.execute("""
                        INSERT INTO wp_wc_product_meta_lookup 
                        (product_id, sku, stock_status)
                        VALUES (%s, %s, 'instock')
                        ON DUPLICATE KEY UPDATE sku = %s
                    """, (prod['id'], prod['sku'], prod['sku']))
            except Error as e:
                pass  # Product might not need lookup entry
        
        connection.commit()
        logger.info(f"  Batch {i//BATCH_SIZE + 1}/{(total-1)//BATCH_SIZE + 1}: {min(i+BATCH_SIZE, total)}/{total} products")
    
    cursor.close()
    
    elapsed = time.time() - start_time
    
    logger.info("\n" + "=" * 80)
    logger.info("SYNC COMPLETE!")
    logger.info("=" * 80)
    logger.info(f"Total products updated: {success_meta}")
    logger.info(f"Time taken: {elapsed:.2f} seconds")
    logger.info(f"Speed: {success_meta/elapsed:.0f} products/second")
    logger.info("\n" + "=" * 80)
    logger.info("NEXT STEP:")
    logger.info("Go to: WooCommerce -> Status -> Tools")
    logger.info("Run: 'Regenerate product lookup table'")
    logger.info("=" * 80)

def main():
    """Main entry point - runs immediately"""
    connection = connect_db()
    if not connection:
        return
    
    try:
        auto_sync_skus(connection)
    finally:
        if connection and connection.is_connected():
            connection.close()
            logger.info("\nDatabase connection closed")

if __name__ == "__main__":
    main()
