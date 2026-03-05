"""
Diagnostic Script: Compare Local DB vs Live API
Investigates the SKU discrepancy between local database and WooCommerce API
"""
import mysql.connector
from mysql.connector import Error
from woocommerce import API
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
        logging.FileHandler('sku_diagnostic.log'),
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
            logger.info(f"✓ Connected to local database: {DB_CONFIG['database']}")
            return connection
    except Error as e:
        logger.error(f"✗ Error connecting to MySQL: {e}")
        return None

def get_product_from_db(connection, product_id):
    """Get product data from local database"""
    try:
        cursor = connection.cursor(dictionary=True)
        
        # Get post data
        cursor.execute("""
            SELECT ID, post_title, post_name, post_type, post_status
            FROM wp_posts 
            WHERE ID = %s
        """, (product_id,))
        post = cursor.fetchone()
        
        if not post:
            return None
        
        # Get all meta
        cursor.execute("""
            SELECT meta_key, meta_value
            FROM wp_postmeta 
            WHERE post_id = %s
            ORDER BY meta_key
        """, (product_id,))
        meta = cursor.fetchall()
        
        # Get lookup table data
        cursor.execute("""
            SELECT *
            FROM wp_wc_product_meta_lookup 
            WHERE product_id = %s
        """, (product_id,))
        lookup = cursor.fetchone()
        
        cursor.close()
        
        return {
            'post': post,
            'meta': meta,
            'lookup': lookup
        }
    except Error as e:
        logger.error(f"Error querying database for product {product_id}: {e}")
        return None

def get_product_from_api(product_id):
    """Get product data from API"""
    try:
        response = wcapi.get(f"products/{product_id}")
        if response.status_code == 200:
            return response.json()
        else:
            logger.error(f"API returned status {response.status_code} for product {product_id}")
            return None
    except Exception as e:
        logger.error(f"Error fetching product {product_id} from API: {e}")
        return None

def compare_product(product_id):
    """Compare product data between DB and API"""
    logger.info("\n" + "=" * 80)
    logger.info(f"COMPARING PRODUCT ID: {product_id}")
    logger.info("=" * 80)
    
    # Get from local DB
    connection = connect_db()
    if not connection:
        return
    
    try:
        db_data = get_product_from_db(connection, product_id)
        
        if not db_data:
            logger.warning(f"Product {product_id} not found in local database")
            return
        
        logger.info("\n--- LOCAL DATABASE ---")
        logger.info(f"Title: {db_data['post']['post_title']}")
        logger.info(f"Slug: {db_data['post']['post_name']}")
        logger.info(f"Status: {db_data['post']['post_status']}")
        
        # Check for _sku in meta
        sku_meta = [m for m in db_data['meta'] if m['meta_key'] == '_sku']
        if sku_meta:
            logger.info(f"✓ _sku in postmeta: {sku_meta[0]['meta_value']}")
        else:
            logger.warning("✗ _sku NOT in postmeta")
        
        # Check lookup table
        if db_data['lookup']:
            lookup_sku = db_data['lookup'].get('sku', '')
            if lookup_sku:
                logger.info(f"✓ SKU in lookup table: {lookup_sku}")
            else:
                logger.warning("✗ SKU empty in lookup table")
        else:
            logger.warning("✗ Product not in lookup table")
        
        # Get from API
        logger.info("\n--- LIVE API ---")
        api_data = get_product_from_api(product_id)
        
        if not api_data:
            logger.warning(f"Product {product_id} not found via API")
            return
        
        api_sku = api_data.get('sku', '')
        api_name = api_data.get('name', '')
        api_slug = api_data.get('slug', '')
        api_status = api_data.get('status', '')
        
        logger.info(f"Name: {api_name}")
        logger.info(f"Slug: {api_slug}")
        logger.info(f"Status: {api_status}")
        
        if api_sku:
            logger.info(f"✓ SKU from API: {api_sku}")
        else:
            logger.warning("✗ SKU empty from API")
        
        # Compare
        logger.info("\n--- COMPARISON ---")
        if sku_meta and api_sku:
            if sku_meta[0]['meta_value'] == api_sku:
                logger.info("✓ SKUs MATCH between DB and API")
            else:
                logger.warning(f"✗ SKUs DIFFER: DB='{sku_meta[0]['meta_value']}', API='{api_sku}'")
        elif not sku_meta and api_sku:
            logger.warning(f"✗ SKU missing in DB but EXISTS in API: '{api_sku}'")
            logger.warning("   This suggests the API is reading from a different source!")
        elif sku_meta and not api_sku:
            logger.warning(f"✗ SKU exists in DB but MISSING in API")
        else:
            logger.warning("✗ SKU missing in BOTH DB and API")
        
    finally:
        if connection and connection.is_connected():
            connection.close()

def check_random_products_with_missing_skus():
    """Find products in local DB missing SKUs and compare with API"""
    logger.info("\n" + "=" * 80)
    logger.info("FINDING PRODUCTS WITH MISSING SKUs IN LOCAL DB")
    logger.info("=" * 80)
    
    connection = connect_db()
    if not connection:
        return
    
    try:
        cursor = connection.cursor(dictionary=True)
        
        # Find products without _sku in postmeta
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
            LIMIT 10
        """)
        
        missing_sku_products = cursor.fetchall()
        cursor.close()
        
        if not missing_sku_products:
            logger.info("✓ All published products in local DB have _sku meta key!")
            return
        
        logger.info(f"Found {len(missing_sku_products)} products without _sku in local DB:")
        for prod in missing_sku_products:
            logger.info(f"  ID {prod['ID']}: {prod['post_title'][:50]}")
        
        # Check first few against API
        logger.info("\nChecking these products against live API...")
        for prod in missing_sku_products[:5]:
            time.sleep(0.5)  # Rate limiting
            compare_product(prod['ID'])
    
    finally:
        if connection and connection.is_connected():
            connection.close()

def test_specific_products():
    """Test specific product IDs mentioned in the original issue"""
    test_ids = [224476, 192369]  # 224476 was problematic, 192369 was working
    
    for product_id in test_ids:
        compare_product(product_id)
        time.sleep(1)

def check_db_table_counts():
    """Compare counts between different tables"""
    logger.info("\n" + "=" * 80)
    logger.info("DATABASE TABLE COUNTS")
    logger.info("=" * 80)
    
    connection = connect_db()
    if not connection:
        return
    
    try:
        cursor = connection.cursor(dictionary=True)
        
        # Total products
        cursor.execute("""
            SELECT COUNT(*) as count
            FROM wp_posts 
            WHERE post_type = 'product' AND post_status = 'publish'
        """)
        total_products = cursor.fetchone()['count']
        logger.info(f"Total published products: {total_products}")
        
        # Products with _sku
        cursor.execute("""
            SELECT COUNT(DISTINCT post_id) as count
            FROM wp_postmeta 
            WHERE meta_key = '_sku'
            AND post_id IN (
                SELECT ID FROM wp_posts WHERE post_type = 'product' AND post_status = 'publish'
            )
        """)
        products_with_sku = cursor.fetchone()['count']
        logger.info(f"Products with _sku meta: {products_with_sku}")
        
        # Products in lookup table
        cursor.execute("""
            SELECT COUNT(*) as count
            FROM wp_wc_product_meta_lookup 
            WHERE product_id IN (
                SELECT ID FROM wp_posts WHERE post_type = 'product' AND post_status = 'publish'
            )
        """)
        products_in_lookup = cursor.fetchone()['count']
        logger.info(f"Products in lookup table: {products_in_lookup}")
        
        # Products with non-empty SKU in lookup
        cursor.execute("""
            SELECT COUNT(*) as count
            FROM wp_wc_product_meta_lookup 
            WHERE sku IS NOT NULL AND sku != ''
            AND product_id IN (
                SELECT ID FROM wp_posts WHERE post_type = 'product' AND post_status = 'publish'
            )
        """)
        lookup_with_sku = cursor.fetchone()['count']
        logger.info(f"Products with SKU in lookup: {lookup_with_sku}")
        
        logger.info(f"\nMissing _sku meta: {total_products - products_with_sku}")
        logger.info(f"Missing from lookup: {total_products - products_in_lookup}")
        
        cursor.close()
    finally:
        if connection and connection.is_connected():
            connection.close()

def main():
    logger.info("=" * 80)
    logger.info("SKU DIAGNOSTIC TOOL - DB vs API Comparison")
    logger.info("=" * 80)
    
    # First, check table counts
    check_db_table_counts()
    
    # Test specific products from the original issue
    test_specific_products()
    
    # Find and test products with missing SKUs
    check_random_products_with_missing_skus()
    
    logger.info("\n" + "=" * 80)
    logger.info("DIAGNOSTIC COMPLETE")
    logger.info("=" * 80)
    logger.info("Check sku_diagnostic.log for full details")

if __name__ == "__main__":
    main()
