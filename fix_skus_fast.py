"""
Fast Fix Missing SKUs via WooCommerce API (Async Version)
Uses async/concurrent requests to speed up processing
"""
import re
import logging
import asyncio
import aiohttp
from typing import List, Dict, Optional, Tuple
import time
from requests.auth import HTTPBasicAuth
import base64

# API Credentials
WP_URL = "https://maxusvanparts.acstestweb.co.uk/"
CONSUMER_KEY = "ck_25e08d3d9ab1625648f25ccefa4080e8497f7c69"
CONSUMER_SECRET = "cs_d493ee9d22846bb489fd20e7a07b494199b3cfd2"

# Performance settings
MAX_CONCURRENT_REQUESTS = 10  # Number of concurrent API requests
BATCH_SIZE = 50  # Number of products to process in each batch

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('sku_fix_async.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

def extract_sku_from_slug(slug: str) -> Optional[str]:
    """Extract SKU from product slug"""
    if not slug:
        return None
    
    # Pattern 1: C followed by numbers at the end
    match = re.search(r'-([cC]\d+)$', slug)
    if match:
        return match.group(1).upper()
    
    # Pattern 2: Numbers with hyphens at the end
    match = re.search(r'-(\d+(?:-\d+)+)$', slug)
    if match:
        return match.group(1)
    
    # Pattern 3: Just numbers at the end
    match = re.search(r'-(\d+)$', slug)
    if match:
        return match.group(1)
    
    return None

class WooCommerceAsync:
    """Async WooCommerce API client"""
    
    def __init__(self, url: str, consumer_key: str, consumer_secret: str):
        self.url = url.rstrip('/')
        self.consumer_key = consumer_key
        self.consumer_secret = consumer_secret
        self.base_url = f"{self.url}/wp-json/wc/v3"
        
        # Create auth header
        credentials = f"{consumer_key}:{consumer_secret}"
        encoded = base64.b64encode(credentials.encode()).decode()
        self.headers = {
            'Authorization': f'Basic {encoded}',
            'Content-Type': 'application/json'
        }
    
    async def get_products(self, session: aiohttp.ClientSession, page: int, per_page: int = 100) -> List[Dict]:
        """Get products page"""
        url = f"{self.base_url}/products"
        params = {
            'page': page,
            'per_page': per_page,
            'status': 'publish'
        }
        
        try:
            async with session.get(url, headers=self.headers, params=params, timeout=30) as response:
                if response.status == 200:
                    return await response.json()
                else:
                    logger.error(f"Failed to fetch page {page}: {response.status}")
                    return []
        except Exception as e:
            logger.error(f"Error fetching page {page}: {str(e)}")
            return []
    
    async def update_product_sku(self, session: aiohttp.ClientSession, product_id: int, sku: str) -> bool:
        """Update product SKU"""
        url = f"{self.base_url}/products/{product_id}"
        data = {"sku": sku}
        
        try:
            async with session.put(url, headers=self.headers, json=data, timeout=30) as response:
                if response.status == 200:
                    return True
                else:
                    text = await response.text()
                    logger.error(f"Failed to update product {product_id}: {response.status} - {text[:200]}")
                    return False
        except Exception as e:
            logger.error(f"Error updating product {product_id}: {str(e)}")
            return False

async def fetch_all_products(api: WooCommerceAsync) -> List[Dict]:
    """Fetch all products using concurrent requests"""
    logger.info("Fetching all products...")
    start_time = time.time()
    
    all_products = []
    
    # Create session with connection pooling
    connector = aiohttp.TCPConnector(limit=MAX_CONCURRENT_REQUESTS)
    timeout = aiohttp.ClientTimeout(total=300)
    
    async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
        # First, get page 1 to determine total pages
        first_page = await api.get_products(session, 1, 100)
        if not first_page:
            logger.error("Failed to fetch first page")
            return []
        
        all_products.extend(first_page)
        logger.info(f"Fetched page 1: {len(first_page)} products")
        
        # If we got less than 100, we're done
        if len(first_page) < 100:
            elapsed = time.time() - start_time
            logger.info(f"✓ Total products fetched: {len(all_products)} in {elapsed:.1f}s")
            return all_products
        
        # Estimate total pages (we'll fetch until we get empty results)
        # Fetch multiple pages concurrently
        page = 2
        batch_num = 1
        
        while True:
            # Create batch of page requests
            pages_to_fetch = list(range(page, page + MAX_CONCURRENT_REQUESTS))
            
            logger.info(f"Fetching batch {batch_num}: pages {pages_to_fetch[0]}-{pages_to_fetch[-1]}...")
            
            # Fetch pages concurrently
            tasks = [api.get_products(session, p, 100) for p in pages_to_fetch]
            results = await asyncio.gather(*tasks)
            
            # Add results
            empty_count = 0
            for page_num, products in zip(pages_to_fetch, results):
                if products:
                    all_products.extend(products)
                    logger.info(f"  Page {page_num}: {len(products)} products")
                else:
                    empty_count += 1
            
            # If all pages were empty, we're done
            if empty_count == len(pages_to_fetch):
                break
            
            # If any page had less than 100 products, we're near the end
            if any(len(r) < 100 for r in results if r):
                break
            
            page += MAX_CONCURRENT_REQUESTS
            batch_num += 1
    
    elapsed = time.time() - start_time
    logger.info(f"✓ Total products fetched: {len(all_products)} in {elapsed:.1f}s")
    return all_products

async def update_products_batch(api: WooCommerceAsync, products_to_fix: List[Dict]) -> Tuple[int, int]:
    """Update products in batches with concurrent requests"""
    logger.info(f"Updating {len(products_to_fix)} products...")
    start_time = time.time()
    
    success_count = 0
    error_count = 0
    
    connector = aiohttp.TCPConnector(limit=MAX_CONCURRENT_REQUESTS)
    timeout = aiohttp.ClientTimeout(total=300)
    
    async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
        # Process in batches
        for i in range(0, len(products_to_fix), BATCH_SIZE):
            batch = products_to_fix[i:i + BATCH_SIZE]
            batch_num = i // BATCH_SIZE + 1
            
            logger.info(f"Processing batch {batch_num}/{(len(products_to_fix) + BATCH_SIZE - 1) // BATCH_SIZE}: "
                       f"{len(batch)} products...")
            
            # Create tasks for concurrent updates
            tasks = [
                api.update_product_sku(session, prod['id'], prod['extracted_sku'])
                for prod in batch
            ]
            
            # Execute concurrently
            results = await asyncio.gather(*tasks)
            
            # Count results
            batch_success = sum(1 for r in results if r)
            batch_errors = len(results) - batch_success
            success_count += batch_success
            error_count += batch_errors
            
            # Log progress
            for prod, success in zip(batch, results):
                if success:
                    logger.info(f"  ✓ Updated {prod['id']}: {prod['name'][:50]} → SKU: {prod['extracted_sku']}")
                else:
                    logger.error(f"  ✗ Failed {prod['id']}: {prod['name'][:50]}")
            
            logger.info(f"  Batch complete: {batch_success} success, {batch_errors} errors")
            
            # Small delay between batches to be nice to the server
            if i + BATCH_SIZE < len(products_to_fix):
                await asyncio.sleep(0.5)
    
    elapsed = time.time() - start_time
    logger.info(f"✓ Update complete in {elapsed:.1f}s: {success_count} success, {error_count} errors")
    
    return success_count, error_count

async def analyze_and_fix_products(dry_run: bool = True):
    """Analyze all products and fix missing SKUs"""
    logger.info("=" * 80)
    logger.info("WooCommerce SKU Fixer (Fast Async Version)")
    logger.info("=" * 80)
    
    if dry_run:
        logger.info("DRY RUN MODE - No changes will be made")
    else:
        logger.info("LIVE MODE - Changes will be applied to WordPress")
    
    # Initialize API client
    api = WooCommerceAsync(WP_URL, CONSUMER_KEY, CONSUMER_SECRET)
    
    # Fetch all products concurrently
    all_products = await fetch_all_products(api)
    
    if not all_products:
        logger.error("No products fetched!")
        return
    
    # Analyze products
    missing_sku = []
    has_sku = []
    can_fix = []
    cannot_fix = []
    
    for product in all_products:
        product_id = product.get('id')
        product_name = product.get('name', 'Unknown')
        product_slug = product.get('slug', '')
        current_sku = product.get('sku', '')
        
        if not current_sku or current_sku.strip() == '':
            missing_sku.append(product)
            
            # Try to extract SKU from slug
            extracted_sku = extract_sku_from_slug(product_slug)
            if extracted_sku:
                can_fix.append({
                    'id': product_id,
                    'name': product_name,
                    'slug': product_slug,
                    'extracted_sku': extracted_sku
                })
            else:
                cannot_fix.append({
                    'id': product_id,
                    'name': product_name,
                    'slug': product_slug
                })
        else:
            has_sku.append(product)
    
    # Report findings
    logger.info("\n" + "=" * 80)
    logger.info("ANALYSIS RESULTS")
    logger.info("=" * 80)
    logger.info(f"Products with SKU: {len(has_sku)}")
    logger.info(f"Products without SKU: {len(missing_sku)}")
    logger.info(f"  - Can auto-fix: {len(can_fix)}")
    logger.info(f"  - Need manual fix: {len(cannot_fix)}")
    
    # Show samples
    if can_fix:
        logger.info("\nSample products that can be fixed (first 20):")
        for prod in can_fix[:20]:
            logger.info(f"  ID {prod['id']:6d}: {prod['slug'][:50]:50s} → SKU: {prod['extracted_sku']}")
    
    if cannot_fix:
        logger.info("\nSample products that need manual attention (first 10):")
        for prod in cannot_fix[:10]:
            logger.info(f"  ID {prod['id']:6d}: {prod['slug'][:60]}")
    
    # Fix products
    if can_fix and not dry_run:
        logger.info("\n" + "=" * 80)
        logger.info("UPDATING PRODUCTS")
        logger.info("=" * 80)
        
        success_count, error_count = await update_products_batch(api, can_fix)
        
        logger.info("\n" + "=" * 80)
        logger.info("UPDATE COMPLETE")
        logger.info("=" * 80)
        logger.info(f"✓ Successfully updated: {success_count}")
        logger.info(f"✗ Failed to update: {error_count}")
        logger.info(f"Total processed: {len(can_fix)}")
    elif can_fix:
        logger.info(f"\n✓ Would update {len(can_fix)} products in fast async mode")
        logger.info("\nRun with dry_run=False to apply changes")
    
    # Save report
    report_path = 'sku_fix_report_async.txt'
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write("WooCommerce SKU Fix Report (Async)\n")
        f.write("=" * 80 + "\n\n")
        f.write(f"Total products: {len(all_products)}\n")
        f.write(f"Products with SKU: {len(has_sku)}\n")
        f.write(f"Products without SKU: {len(missing_sku)}\n")
        f.write(f"  - Can auto-fix: {len(can_fix)}\n")
        f.write(f"  - Need manual fix: {len(cannot_fix)}\n\n")
        
        if can_fix:
            f.write("Products that can be auto-fixed:\n")
            f.write("-" * 80 + "\n")
            for prod in can_fix:
                f.write(f"ID: {prod['id']}, Name: {prod['name']}, SKU: {prod['extracted_sku']}\n")
        
        if cannot_fix:
            f.write("\n\nProducts that need manual attention:\n")
            f.write("-" * 80 + "\n")
            for prod in cannot_fix:
                f.write(f"ID: {prod['id']}, Name: {prod['name']}, Slug: {prod['slug']}\n")
    
    logger.info(f"\n✓ Report saved to: {report_path}")

def main():
    """Main function"""
    # First run in dry-run mode
    asyncio.run(analyze_and_fix_products(dry_run=True))
    
    # Ask for confirmation
    print("\n" + "=" * 80)
    print("Ready to apply fixes to your live WordPress site?")
    print("=" * 80)
    print(f"This will use {MAX_CONCURRENT_REQUESTS} concurrent connections for speed.")
    response = input("\nType 'YES' to update products online, anything else to cancel: ")
    
    if response.strip().upper() == 'YES':
        asyncio.run(analyze_and_fix_products(dry_run=False))
    else:
        print("\n✗ Cancelled - no changes made to WordPress")

if __name__ == "__main__":
    main()
