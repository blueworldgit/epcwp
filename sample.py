"""
WordPress/WooCommerce Price Loader
Loads pricing data from JSON files into WooCommerce products
"""
import os
import json
import logging
from woocommerce import API

# API Credentials
WP_URL = "https://maxusvanparts.acstestweb.co.uk/"
CONSUMER_KEY = "ck_25e08d3d9ab1625648f25ccefa4080e8497f7c69"
CONSUMER_SECRET = "cs_d493ee9d22846bb489fd20e7a07b494199b3cfd2"

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('wp_pricing_loader.log'),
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

def extract_value_from_inputs(all_inputs, index):
    """Extract value from allInputs array by index"""
    try:
        if index < len(all_inputs):
            input_item = all_inputs[index]
            if isinstance(input_item, dict):
                return input_item.get('value', '')
            else:
                return str(input_item) if input_item else ''
        return ''
    except (IndexError, TypeError):
        return ''

def find_all_products_by_sku(sku):
    """
    Find all products and variations matching a SKU
    Returns list of tuples: (product_id, variation_id, product_name, is_variation)
    """
    matches = []
    
    try:
        # Search for products with this SKU - WooCommerce will return both products and variations
        response = wcapi.get("products", params={"sku": sku, "per_page": 100})
        
        if response.status_code == 200:
            products = response.json()
            for product in products:
                product_id = product.get('id')
                product_name = product.get('name', 'Unknown Product')
                product_type = product.get('type', '')
                
                # Check if this is a variable product (which could have variations with this SKU)
                if product_type == 'variable':
                    # Get variations for this specific product
                    var_response = wcapi.get(f"products/{product_id}/variations", params={"per_page": 100})
                    
                    if var_response.status_code == 200:
                        variations = var_response.json()
                        variation_found = False
                        for variation in variations:
                            var_sku = variation.get('sku', '')
                            if var_sku == sku:
                                variation_found = True
                                variation_id = variation.get('id')
                                # Build variation name with attributes
                                attributes = variation.get('attributes', [])
                                attr_str = ', '.join([f"{attr.get('name')}: {attr.get('option')}" for attr in attributes])
                                var_name = f"{product_name} - {attr_str}" if attr_str else f"{product_name} - Variation {variation_id}"
                                matches.append((product_id, variation_id, var_name, True))
                                logger.info(f"Found variation: {var_name} (Parent: {product_id}, Variation: {variation_id}) with SKU: {sku}")
                        
                        # If no variation matched, the parent product itself has this SKU
                        if not variation_found:
                            matches.append((product_id, None, product_name, False))
                            logger.info(f"Found variable product: {product_name} (ID: {product_id}) with SKU: {sku}")
                else:
                    # Simple product or variation (variation type is 'variation')
                    matches.append((product_id, None, product_name, False))
                    logger.info(f"Found product: {product_name} (ID: {product_id}) with SKU: {sku}")
        else:
            logger.warning(f"Failed to search for SKU {sku}: {response.status_code}")
    
    except Exception as e:
        logger.error(f"Error searching for SKU {sku}: {str(e)}")
    
    return matches

def update_product_price(product_id, variation_id, price, is_variation):
    """
    Update price for a product or variation
    Returns True if successful
    """
    try:
        price_data = {
            "regular_price": str(price)
        }
        
        if is_variation:
            # Update variation price
            response = wcapi.put(f"products/{product_id}/variations/{variation_id}", price_data)
        else:
            # Update simple product price
            response = wcapi.put(f"products/{product_id}", price_data)
        
        if response.status_code == 200:
            return True
        else:
            logger.error(f"Failed to update price: {response.status_code} - {response.text}")
            return False
    
    except Exception as e:
        logger.error(f"Error updating price: {str(e)}")
        return False

def process_json_file(json_path, report_file):
    """Process a single JSON file and update prices in WooCommerce"""
    try:
        logger.info(f"Processing file: {json_path}")
        
        with open(json_path, 'r', encoding='utf-8') as file:
            data = json.load(file)
        
        # Extract the allInputs directly from the root level
        all_inputs = data.get('allInputs', [])
        
        # Extract SKU (index 3) and Price (index 24)
        sku = extract_value_from_inputs(all_inputs, 3)
        price = extract_value_from_inputs(all_inputs, 24)
        
        if not sku:
            # Fallback to filename
            filename = os.path.basename(json_path)
            sku = filename.replace('.json', '')
            logger.warning(f"No SKU found in JSON, using filename: {sku}")
        
        if not price:
            logger.warning(f"No price found for SKU {sku} in {json_path}")
            return
        
        # Validate price is numeric
        try:
            price_float = float(price)
            if price_float <= 0:
                logger.warning(f"Invalid price {price} for SKU {sku}, skipping")
                return
        except ValueError:
            logger.warning(f"Non-numeric price '{price}' for SKU {sku}, skipping")
            return
        
        logger.info(f"SKU: {sku}, Price: {price}")
        
        # Find all products/variations with this SKU
        matches = find_all_products_by_sku(sku)
        
        if not matches:
            logger.warning(f"No products found with SKU: {sku}")
            return
        
        logger.info(f"Found {len(matches)} product(s)/variation(s) to update for SKU: {sku}")
        
        # Update each match
        success_count = 0
        for product_id, variation_id, product_name, is_variation in matches:
            if update_product_price(product_id, variation_id, price, is_variation):
                success_count += 1
                logger.info(f"Updated price to {price} for: {product_name}")
                
                # Write to report file
                report_file.write(f"SKU: {sku} | Product: {product_name} | Price: £{price}\n")
            else:
                logger.error(f"Failed to update price for: {product_name}")
        
        logger.info(f"Successfully updated {success_count} of {len(matches)} products for SKU: {sku}")
    
    except json.JSONDecodeError as e:
        logger.error(f"JSON decode error in {json_path}: {str(e)}")
    except Exception as e:
        logger.error(f"Error processing {json_path}: {str(e)}")

def process_folder(folder_path):
    """Process all JSON files in a folder"""
    if not os.path.exists(folder_path):
        logger.error(f"Folder does not exist: {folder_path}")
        return
    
    if not os.path.isdir(folder_path):
        logger.error(f"Path is not a directory: {folder_path}")
        return
    
    json_files = []
    for file_name in os.listdir(folder_path):
        if file_name.lower().endswith('.json'):
            json_files.append(os.path.join(folder_path, file_name))
    
    if not json_files:
        logger.warning(f"No JSON files found in folder: {folder_path}")
        return
    
    logger.info(f"Found {len(json_files)} JSON files to process")
    
    # Open report file
    report_path = os.path.join(os.getcwd(), 'updated_prices.txt')
    with open(report_path, 'w', encoding='utf-8') as report_file:
        report_file.write("WordPress Price Update Report\n")
        report_file.write("=" * 80 + "\n\n")
        
        success_count = 0
        error_count = 0
        
        for json_file in json_files:
            try:
                process_json_file(json_file, report_file)
                success_count += 1
            except Exception as e:
                logger.error(f"Failed to process {json_file}: {str(e)}")
                error_count += 1
        
        # Write summary
        report_file.write("\n" + "=" * 80 + "\n")
        report_file.write(f"Processing Summary: {success_count} files processed successfully, {error_count} errors\n")
    
    logger.info(f"Processing complete. Success: {success_count}, Errors: {error_count}")
    logger.info(f"Report saved to: {report_path}")

def main():
    """Main function to run the WordPress pricing data loader"""
    import sys
    
    # Check for command-line argument
    if len(sys.argv) != 2:
        print("Usage: python wppriceloader.py <folder_path>")
        print("Example: python wppriceloader.py pricedata")
        sys.exit(1)
    
    folder_path = sys.argv[1]
    
    # If it's a relative path, make it absolute based on current working directory
    if not os.path.isabs(folder_path):
        folder_path = os.path.join(os.getcwd(), folder_path)
    
    logger.info(f"Starting WordPress pricing data loading from folder: {folder_path}")
    
    try:
        process_folder(folder_path)
        logger.info("WordPress pricing data loading completed successfully")
    except Exception as e:
        logger.error(f"Fatal error during processing: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    main()
