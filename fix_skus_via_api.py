"""
Fix Missing SKUs via WooCommerce API
Extracts SKUs from product slugs and updates products online using the WooCommerce REST API
"""
import re
import logging
from woocommerce import API
import time

# API Credentials
WP_URL = "https://maxusvanparts.acstestweb.co.uk/"
CONSUMER_KEY = "ck_25e08d3d9ab1625648f25ccefa4080e8497f7c69"
CONSUMER_SECRET = "cs_d493ee9d22846bb489fd20e7a07b494199b3cfd2"

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('sku_fix.log'),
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

def extract_sku_from_slug(slug):
    """
    Try to extract SKU from product slug
    Looks for patterns like:
    - product-name-c00017370 (C followed by numbers at the end)
    - product-name-6948-7 (numeric pattern at the end)
    """
    if not slug:
        return None
    
    # Pattern 1: C followed by numbers (like c00017370) at the end
    match = re.search(r'-([cC]\d+)$', slug)
    if match:
        return match.group(1).upper()
    
    # Pattern 2: Numbers with hyphens at the end (like 6948-7)
    match = re.search(r'-(\d+(?:-\d+)+)$', slug)
    if match:
        return match.group(1)
    
    # Pattern 3: Just numbers at the end
    match = re.search(r'-(\d+)$', slug)
    if match:
        return match.group(1)
    
    return None

def get_all_products(page=1, per_page=100):
    """Get all products from WooCommerce"""
    try:
        logger.info(f"Fetching products page {page}...")
        response = wcapi.get("products", params={
            "per_page": per_page,
            "page": page,
            "status": "publish"
        })
        
        if response.status_code == 200:
            products = response.json()
            logger.info(f"Retrieved {len(products)} products from page {page}")
            return products
        else:
            logger.error(f"Failed to fetch products: {response.status_code}")
            return []
    except Exception as e:
        logger.error(f"Error fetching products: {str(e)}")
        return []

def update_product_sku(product_id, sku):
    """Update product SKU via API"""
    try:
        data = {"sku": sku}
        response = wcapi.put(f"products/{product_id}", data)
        
        if response.status_code == 200:
            return True
        else:
            logger.error(f"Failed to update product {product_id}: {response.status_code} - {response.text}")
            return False
    except Exception as e:
        logger.error(f"Error updating product {product_id}: {str(e)}")
        return False

def analyze_and_fix_products(dry_run=True):
    """Analyze all products and fix missing SKUs"""
    logger.info("=" * 80)
    logger.info("WooCommerce SKU Fixer (API Mode)")
    logger.info("=" * 80)
    
    if dry_run:
        logger.info("DRY RUN MODE - No changes will be made")
    else:
        logger.info("LIVE MODE - Changes will be applied to WordPress")
    
    all_products = []
    page = 1
    
    # Fetch all products
    while True:
        products = get_all_products(page=page)
        if not products:
            break
        all_products.extend(products)
        
        # Check if there are more pages
        if len(products) < 100:
            break
        page += 1
        time.sleep(0.5)  # Rate limiting
    
    logger.info(f"\n✓ Total products fetched: {len(all_products)}")
    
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
        logger.info("\nSample products that need manual attention (first 20):")
        for prod in cannot_fix[:20]:
            logger.info(f"  ID {prod['id']:6d}: {prod['slug'][:60]}")
    
    # Fix products
    if can_fix:
        logger.info("\n" + "=" * 80)
        if dry_run:
            logger.info("WOULD UPDATE (Dry Run)")
        else:
            logger.info("UPDATING PRODUCTS")
        logger.info("=" * 80)
        
        success_count = 0
        error_count = 0
        
        for i, prod in enumerate(can_fix):
            if dry_run:
                logger.info(f"Would update product {prod['id']} ({prod['name']}) with SKU: {prod['extracted_sku']}")
            else:
                if update_product_sku(prod['id'], prod['extracted_sku']):
                    success_count += 1
                    logger.info(f"✓ Updated product {prod['id']} ({prod['name']}) with SKU: {prod['extracted_sku']}")
                else:
                    error_count += 1
                    logger.error(f"✗ Failed to update product {prod['id']} ({prod['name']})")
                
                # Rate limiting - don't hammer the API
                if (i + 1) % 10 == 0:
                    logger.info(f"Progress: {i + 1}/{len(can_fix)} products processed...")
                    time.sleep(1)
                else:
                    time.sleep(0.2)
        
        if not dry_run:
            logger.info("\n" + "=" * 80)
            logger.info("UPDATE COMPLETE")
            logger.info("=" * 80)
            logger.info(f"✓ Successfully updated: {success_count}")
            logger.info(f"✗ Failed to update: {error_count}")
            logger.info(f"Total processed: {len(can_fix)}")
        else:
            logger.info(f"\n✓ Would update {len(can_fix)} products")
            logger.info("\nRun with DRY_RUN=False to apply changes")
    
    # Save report
    report_path = 'sku_fix_report.txt'
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write("WooCommerce SKU Fix Report\n")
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
    analyze_and_fix_products(dry_run=True)
    
    # Ask for confirmation
    print("\n" + "=" * 80)
    print("Ready to apply fixes to your live WordPress site?")
    print("=" * 80)
    response = input("\nType 'YES' to update products online, anything else to cancel: ")
    
    if response.strip().upper() == 'YES':
        analyze_and_fix_products(dry_run=False)
    else:
        print("\n✗ Cancelled - no changes made to WordPress")

if __name__ == "__main__":
    main()
