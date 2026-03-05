"""
SKU Sync Tool - Sync SKUs from multiple sources to proper WooCommerce fields
Syncs from: wp_sku_vin_mapping table, product/variation slugs, and API
To: wp_postmeta (_sku), wp_wc_product_meta_lookup, and via API
"""
import mysql.connector
from mysql.connector import Error
from woocommerce import API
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

# API Credentials
WP_URL = "https://maxusvanparts.acstestweb.co.uk/"
CONSUMER_KEY = "ck_25e08d3d9ab1625648f25ccefa4080e8497f7c69"
CONSUMER_SECRET = "cs_d493ee9d22846bb489fd20e7a07b494199b3cfd2"

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('sku_sync.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Initialize WooCommerce API
wcapi = API(
    url=WP_URL,
    consumer_key=CONSUMER_KEY,
    consumer_secret=CONSUMER_SECRET,
    version="wc/v3",
    timeout=30
)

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
    
    # Pattern 1: C followed by numbers at the end (C00017370)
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

def get_products_needing_sku_fix(connection):
    """Get all products that need SKU syncing"""
    logger.info("\nAnalyzing products...")
    
    cursor = connection.cursor(dictionary=True)
    
    # Get all published products without _sku
    cursor.execute("""
        SELECT p.ID, p.post_title, p.post_name, p.post_parent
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
        ORDER BY p.ID
    """)
    
    products_without_sku = cursor.fetchall()
    logger.info(f"Found {len(products_without_sku)} products without _sku")
    
    # Now find SKUs for these products from various sources
    products_to_fix = []
    
    for product in products_without_sku:
        product_id = product['ID']
        slug = product['post_name']
        
        sku_found = None
        source = None
        
        # Source 1: Extract from slug
        extracted_sku = extract_sku_from_slug(slug)
        if extracted_sku:
            sku_found = extracted_sku
            source = "slug"
        
        # Source 2: Check wp_sku_vin_mapping (search for any reference to this product)
        if not sku_found:
            cursor.execute("""
                SELECT DISTINCT sku 
                FROM wp_sku_vin_mapping 
                WHERE variation_id = %s OR sku IN (
                    SELECT SUBSTRING_INDEX(post_name, '-', -1)
                    FROM wp_posts 
                    WHERE ID = %s AND post_name LIKE '%%-%'
                )
                LIMIT 1
            """, (product_id, product_id))
            vin_result = cursor.fetchone()
            if vin_result and vin_result['sku']:
                sku_found = vin_result['sku']
                source = "sku_vin_mapping"
        
        # Source 3: Check if this is a variation - get parent product's images with SKU
        if not sku_found and product['post_parent']:
            cursor.execute("""
                SELECT post_name 
                FROM wp_posts 
                WHERE post_parent = %s 
                AND post_type = 'attachment'
                AND post_name LIKE 'b%%' OR post_name LIKE 'c%%'
                ORDER BY ID 
                LIMIT 1
            """, (product['post_parent'],))
            attachment_result = cursor.fetchone()
            if attachment_result:
                # Extract SKU from attachment name
                att_sku = re.search(r'^([bcBC]\d+)', attachment_result['post_name'])
                if att_sku:
                    sku_found = att_sku.group(1).upper()
                    source = "parent_attachment"
        
        if sku_found:
            products_to_fix.append({
                'id': product_id,
                'title': product['post_title'],
                'slug': slug,
                'sku': sku_found,
                'source': source,
                'is_variation': product['post_parent'] != 0
            })
    
    cursor.close()
    
    logger.info(f"Can fix SKUs for {len(products_to_fix)} products")
    return products_to_fix

def fix_sku_in_database(connection, product_id, sku):
    """Write SKU to database (postmeta and lookup table)"""
    try:
        cursor = connection.cursor()
        
        # 1. Insert/Update in wp_postmeta
        cursor.execute("""
            INSERT INTO wp_postmeta (post_id, meta_key, meta_value)
            VALUES (%s, '_sku', %s)
            ON DUPLICATE KEY UPDATE meta_value = %s
        """, (product_id, sku, sku))
        
        # 2. Update wp_wc_product_meta_lookup if row exists
        cursor.execute("""
            UPDATE wp_wc_product_meta_lookup 
            SET sku = %s 
            WHERE product_id = %s
        """, (sku, product_id))
        
        # If no row existed, insert one
        if cursor.rowcount == 0:
            cursor.execute("""
                INSERT INTO wp_wc_product_meta_lookup 
                (product_id, sku, stock_status, stock_quantity)
                VALUES (%s, %s, 'instock', NULL)
                ON DUPLICATE KEY UPDATE sku = %s
            """, (product_id, sku, sku))
        
        connection.commit()
        cursor.close()
        return True
    except Error as e:
        logger.error(f"Database error for product {product_id}: {e}")
        return False

def fix_sku_via_api(product_id, sku, is_variation, parent_id=None):
    """Update SKU via WooCommerce API"""
    try:
        if is_variation and parent_id:
            response = wcapi.put(f"products/{parent_id}/variations/{product_id}", {"sku": sku})
        else:
            response = wcapi.put(f"products/{product_id}", {"sku": sku})
        
        return response.status_code == 200
    except Exception as e:
        logger.error(f"API error for product {product_id}: {e}")
        return False

def sync_skus(dry_run=True):
    """Main sync function"""
    logger.info("=" * 80)
    logger.info("SKU SYNC TOOL")
    logger.info("=" * 80)
    
    if dry_run:
        logger.info("DRY RUN MODE - No changes will be made")
    else:
        logger.info("LIVE MODE - Changes will be written")
    
    connection = connect_db()
    if not connection:
        return
    
    try:
        # Get products that need fixing
        products_to_fix = get_products_needing_sku_fix(connection)
        
        if not products_to_fix:
            logger.info("\nNo products need SKU fixing!")
            return
        
        # Show samples
        logger.info("\nSample products to fix (first 20):")
        for prod in products_to_fix[:20]:
            logger.info(f"  ID {prod['id']:6d}: {prod['slug'][:50]:50s} -> SKU: {prod['sku']:15s} (from: {prod['source']})")
        
        if dry_run:
            logger.info(f"\nWould fix {len(products_to_fix)} products")
            logger.info("\nBreakdown by source:")
            from collections import Counter
            sources = Counter(p['source'] for p in products_to_fix)
            for source, count in sources.items():
                logger.info(f"  {source}: {count}")
            return
        
        # Actually fix them
        logger.info(f"\nFixing {len(products_to_fix)} products...")
        logger.info("Strategy: Database first, then API for verification\n")
        
        success_db = 0
        success_api = 0
        errors = 0
        
        for i, prod in enumerate(products_to_fix):
            try:
                # Fix in database
                if fix_sku_in_database(connection, prod['id'], prod['sku']):
                    success_db += 1
                    logger.info(f"  [{i+1}/{len(products_to_fix)}] DB OK: {prod['id']} -> {prod['sku']}")
                    
                    # Also update via API to ensure everything is in sync
                    # But do this in smaller batches to avoid rate limiting
                    if i % 5 == 0:  # Every 5th product, also update via API
                        if fix_sku_via_api(prod['id'], prod['sku'], prod['is_variation']):
                            success_api += 1
                            logger.info(f"      API OK: {prod['id']}")
                        time.sleep(0.3)  # Rate limiting
                else:
                    errors += 1
                    logger.error(f"  [{i+1}/{len(products_to_fix)}] FAILED: {prod['id']}")
                
                # Progress update every 100 products
                if (i + 1) % 100 == 0:
                    logger.info(f"\n  Progress: {i+1}/{len(products_to_fix)} processed...")
                    logger.info(f"  Success: {success_db} | Errors: {errors}\n")
                    time.sleep(0.5)
                    
            except Exception as e:
                errors += 1
                logger.error(f"Error processing product {prod['id']}: {e}")
        
        logger.info("\n" + "=" * 80)
        logger.info("SYNC COMPLETE")
        logger.info("=" * 80)
        logger.info(f"Database updates: {success_db} successful, {errors} errors")
        logger.info(f"API verifications: {success_api} (sampled)")
        logger.info(f"Total processed: {len(products_to_fix)}")
        
        # Recommend regenerating lookup table
        logger.info("\n" + "=" * 80)
        logger.info("NEXT STEP:")
        logger.info("Go to WooCommerce -> Status -> Tools")
        logger.info("Run: 'Regenerate product lookup table'")
        logger.info("This will ensure all caches are properly updated")
        logger.info("=" * 80)
        
    finally:
        if connection and connection.is_connected():
            connection.close()

def main():
    """Main entry point"""
    # First run in dry-run mode
    sync_skus(dry_run=True)
    
    # Ask for confirmation
    print("\n" + "=" * 80)
    print("Ready to sync SKUs?")
    print("=" * 80)
    print("This will:")
    print("1. Write SKUs to wp_postmeta (_sku field)")
    print("2. Update wp_wc_product_meta_lookup table")
    print("3. Verify via API on sample products")
    response = input("\nType 'YES' to proceed: ")
    
    if response.strip().upper() == 'YES':
        sync_skus(dry_run=False)
    else:
        print("\nCancelled - no changes made")

if __name__ == "__main__":
    main()
