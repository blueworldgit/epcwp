"""
Deep SKU Investigation: Find where SKUs are really stored
Investigates all possible storage locations and API behavior
"""
import mysql.connector
from mysql.connector import Error
from woocommerce import API
import requests
import json
import logging
from requests.auth import HTTPBasicAuth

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
    format='%(message)s',
    handlers=[
        logging.FileHandler('deep_investigation.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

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
            return connection
    except Error as e:
        logger.error(f"Error connecting to MySQL: {e}")
        return None

def search_sku_in_all_tables(connection, sku_to_find):
    """Search for a SKU value across ALL tables"""
    logger.info(f"\n{'='*80}")
    logger.info(f"SEARCHING FOR SKU '{sku_to_find}' ACROSS ALL DATABASE TABLES")
    logger.info(f"{'='*80}\n")
    
    try:
        cursor = connection.cursor(dictionary=True)
        
        # Get all table names
        cursor.execute("SHOW TABLES")
        tables = [list(t.values())[0] for t in cursor.fetchall()]
        
        found_in = []
        
        for table in tables:
            try:
                # Get column names for this table
                cursor.execute(f"DESCRIBE {table}")
                columns = [col['Field'] for col in cursor.fetchall()]
                
                # Search in each column for the SKU
                for column in columns:
                    try:
                        query = f"SELECT * FROM {table} WHERE {column} LIKE %s LIMIT 5"
                        cursor.execute(query, (f'%{sku_to_find}%',))
                        results = cursor.fetchall()
                        
                        if results:
                            found_in.append({
                                'table': table,
                                'column': column,
                                'matches': len(results),
                                'sample': results[0]
                            })
                            logger.info(f"FOUND in {table}.{column}: {len(results)} match(es)")
                            for row in results[:2]:  # Show first 2 matches
                                logger.info(f"  Sample: {dict(row)}")
                    except Error:
                        pass  # Skip columns we can't search
            except Error:
                pass  # Skip tables we can't access
        
        cursor.close()
        
        if not found_in:
            logger.info(f"SKU '{sku_to_find}' NOT FOUND in any table!")
        
        return found_in
    except Error as e:
        logger.error(f"Error searching tables: {e}")
        return []

def get_raw_api_response(product_id):
    """Get raw API response with full details"""
    logger.info(f"\n{'='*80}")
    logger.info(f"RAW API RESPONSE FOR PRODUCT {product_id}")
    logger.info(f"{'='*80}\n")
    
    url = f"{WP_URL}/wp-json/wc/v3/products/{product_id}"
    auth = HTTPBasicAuth(CONSUMER_KEY, CONSUMER_SECRET)
    
    try:
        response = requests.get(url, auth=auth, timeout=30)
        
        logger.info(f"Status Code: {response.status_code}")
        logger.info(f"Headers: {dict(response.headers)}\n")
        
        if response.status_code == 200:
            data = response.json()
            
            # Show key fields
            logger.info(f"Product Name: {data.get('name')}")
            logger.info(f"Product SKU: {data.get('sku')}")
            logger.info(f"Product Slug: {data.get('slug')}")
            logger.info(f"Product Type: {data.get('type')}")
            
            # Show ALL meta_data
            meta_data = data.get('meta_data', [])
            if meta_data:
                logger.info(f"\nALL META DATA ({len(meta_data)} items):")
                for meta in meta_data:
                    logger.info(f"  {meta.get('key')}: {str(meta.get('value'))[:100]}")
            
            # Full JSON dump
            logger.info(f"\nFULL JSON RESPONSE:")
            logger.info(json.dumps(data, indent=2)[:3000])  # First 3000 chars
            
            return data
        else:
            logger.error(f"API Error: {response.text}")
            return None
    except Exception as e:
        logger.error(f"Error getting raw API response: {e}")
        return None

def check_all_custom_tables(connection):
    """Look for custom SKU-related tables"""
    logger.info(f"\n{'='*80}")
    logger.info("CHECKING CUSTOM TABLES")
    logger.info(f"{'='*80}\n")
    
    try:
        cursor = connection.cursor(dictionary=True)
        
        # Get all table names
        cursor.execute("SHOW TABLES")
        tables = [list(t.values())[0] for t in cursor.fetchall()]
        
        logger.info("Tables that might store SKU data:\n")
        
        for table in tables:
            if any(keyword in table.lower() for keyword in ['sku', 'product', 'meta', 'import', 'sync']):
                cursor.execute(f"SELECT COUNT(*) as count FROM {table}")
                count = cursor.fetchone()['count']
                
                cursor.execute(f"DESCRIBE {table}")
                columns = cursor.fetchall()
                col_names = [col['Field'] for col in columns]
                
                logger.info(f"Table: {table}")
                logger.info(f"  Row count: {count}")
                logger.info(f"  Columns: {', '.join(col_names)}")
                
                # If it has a sku column, show sample
                if 'sku' in [c.lower() for c in col_names]:
                    cursor.execute(f"SELECT * FROM {table} LIMIT 3")
                    samples = cursor.fetchall()
                    if samples:
                        logger.info(f"  Sample data:")
                        for sample in samples:
                            logger.info(f"    {dict(sample)}")
                logger.info("")
        
        cursor.close()
    except Error as e:
        logger.error(f"Error checking custom tables: {e}")

def test_api_update(product_id, test_sku="TEST_SKU_12345"):
    """Try to update SKU via API and see where it writes"""
    logger.info(f"\n{'='*80}")
    logger.info(f"TEST: UPDATING SKU VIA API")
    logger.info(f"{'='*80}\n")
    
    # Get current SKU
    logger.info(f"Getting current SKU for product {product_id}...")
    current = wcapi.get(f"products/{product_id}").json()
    current_sku = current.get('sku', '')
    logger.info(f"Current SKU from API: '{current_sku}'")
    
    # Update to test SKU
    logger.info(f"\nUpdating to test SKU: '{test_sku}'...")
    response = wcapi.put(f"products/{product_id}", {"sku": test_sku})
    
    if response.status_code == 200:
        logger.info("API update successful!")
        
        # Wait a moment
        import time
        time.sleep(2)
        
        # Check where it was written in DB
        connection = connect_db()
        if connection:
            cursor = connection.cursor(dictionary=True)
            
            # Check postmeta
            cursor.execute("""
                SELECT meta_value FROM wp_postmeta 
                WHERE post_id = %s AND meta_key = '_sku'
            """, (product_id,))
            postmeta_result = cursor.fetchone()
            
            logger.info(f"\nAfter API update:")
            logger.info(f"  In wp_postmeta: {postmeta_result['meta_value'] if postmeta_result else 'NOT FOUND'}")
            
            # Check lookup table
            cursor.execute("""
                SELECT sku FROM wp_wc_product_meta_lookup 
                WHERE product_id = %s
            """, (product_id,))
            lookup_result = cursor.fetchone()
            
            logger.info(f"  In wp_wc_product_meta_lookup: {lookup_result['sku'] if lookup_result else 'NOT FOUND'}")
            
            # Verify via API
            verify = wcapi.get(f"products/{product_id}").json()
            logger.info(f"  Via API again: '{verify.get('sku', '')}'")
            
            cursor.close()
            connection.close()
            
            # Restore original
            logger.info(f"\nRestoring original SKU: '{current_sku}'...")
            wcapi.put(f"products/{product_id}", {"sku": current_sku})
            logger.info("Restored!")
    else:
        logger.error(f"API update failed: {response.status_code} - {response.text}")

def check_wordpress_options(connection):
    """Check if there are any SKU-related settings"""
    logger.info(f"\n{'='*80}")
    logger.info("CHECKING WORDPRESS OPTIONS")
    logger.info(f"{'='*80}\n")
    
    try:
        cursor = connection.cursor(dictionary=True)
        
        cursor.execute("""
            SELECT option_name, option_value 
            FROM wp_options 
            WHERE option_name LIKE '%sku%' 
            OR option_name LIKE '%product%sync%'
            OR option_name LIKE '%import%'
            LIMIT 20
        """)
        
        options = cursor.fetchall()
        if options:
            logger.info("SKU/Import related options:")
            for opt in options:
                value = opt['option_value'][:200] if len(opt['option_value']) < 200 else opt['option_value'][:200] + "..."
                logger.info(f"  {opt['option_name']}: {value}\n")
        else:
            logger.info("No SKU-related options found")
        
        cursor.close()
    except Error as e:
        logger.error(f"Error checking options: {e}")

def main():
    logger.info("="*80)
    logger.info("DEEP SKU STORAGE INVESTIGATION")
    logger.info("="*80)
    
    # Test product ID
    product_id = 224476
    expected_api_sku = "B00004151"  # What API returned
    
    connection = connect_db()
    if not connection:
        return
    
    try:
        # 1. Get raw API response with all details
        api_data = get_raw_api_response(product_id)
        
        # 2. Search for the SKU everywhere in the database
        if api_data and api_data.get('sku'):
            search_sku_in_all_tables(connection, api_data.get('sku'))
        
        # 3. Check all custom tables
        check_all_custom_tables(connection)
        
        # 4. Check WordPress options
        check_wordpress_options(connection)
        
        # 5. Test API update to see where it writes
        logger.info("\n" + "="*80)
        response = input("\nWould you like to test updating the SKU via API? (yes/no): ")
        if response.lower() == 'yes':
            test_api_update(product_id)
        
    finally:
        if connection and connection.is_connected():
            connection.close()
    
    logger.info("\n" + "="*80)
    logger.info("INVESTIGATION COMPLETE")
    logger.info("Check deep_investigation.log for full details")
    logger.info("="*80)

if __name__ == "__main__":
    main()
