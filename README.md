# WooCommerce SKU & Vehicle Mapping Quick Reference

## Quick Start

### Setup on New Machine
```bash
git clone <repo-url>
cd wpimportcollection
python -m venv .venv
.\.venv\Scripts\activate
pip install mysql-connector-python pandas aiohttp woocommerce
```

### Update Database Credentials
Edit DB_CONFIG in each script if needed:
```python
DB_CONFIG = {
    'host': 'localhost',
    'database': 'maximport',
    'user': 'root',
    'password': ''
}
```

## Common Tasks

### 1. Sync Missing SKUs
```bash
.\.venv\Scripts\python.exe sync_skus_auto.py
```
Extracts SKUs from product slugs and updates database.

### 2. Update Vehicle Mappings (from JSON)
```bash
.\.venv\Scripts\python.exe update_vehicle_mappings.py vehicles.json
```
Replaces wp_sku_vin_mapping table with your JSON data.

### 3. Sync to Taxonomy
```bash
.\.venv\Scripts\python.exe sync_vehicles_taxonomy.py
```
Makes taxonomy counts match VIN mapping (shows correct counts in admin).

### 4. Check Specific Product
```bash
.\.venv\Scripts\python.exe check_specific.py 224469
```

### 5. Analyze Vehicle Mappings
```bash
.\.venv\Scripts\python.exe analyze_vehicle_mapping.py
```

## JSON Format for Vehicle Mappings

**Option 1: Detailed (recommended)**
```json
{
  "vehicles": [
    {
      "vin": "LSFAL11A4PA157987",
      "vin_pattern": "LSFAL11A",
      "vehicle_name": "MAXUS DELIVER 9 RWD LUX",
      "vehicle_year": "2023-2024",
      "skus": ["C00091604", "C00121531", ...]
    }
  ]
}
```

**Option 2: Simple**
```json
{
  "LSFAL11A4PA157987": ["C00091604", "C00121531", ...],
  "LSKG5GL16KA060062": ["B00003511", "C00285681", ...]
}
```

## Key Database Tables

- **wp_postmeta** - Product meta including `_sku`
- **wp_wc_product_meta_lookup** - WooCommerce lookup table (regenerate after changes)
- **wp_sku_vin_mapping** - Vehicle compatibility (VIN → SKU)
- **wp_term_relationships** - Taxonomy assignments (less used)

## Important URLs

- **Admin Vehicles:** wp-admin/edit-tags.php?taxonomy=vehicles&post_type=product
- **Product Edit:** wp-admin/post.php?post=XXXXX&action=edit
- **WooCommerce Tools:** wp-admin/admin.php?page=wc-status&tab=tools

## After Bulk Updates

Always regenerate WooCommerce lookup tables:
1. Go to: WooCommerce → Status → Tools
2. Find: "Product lookup tables"
3. Click: "Regenerate"

## Documentation

See **PROJECT_DOCUMENTATION.md** for complete details:
- Full conversation history
- Database structure
- All scripts explained
- Query examples
- Troubleshooting

## File Structure
```
wpimportcollection/
├── analyze_*.py          # Analysis tools
├── check_*.py            # Diagnostic tools
├── sync_*.py             # Sync operations
├── fix_*.py              # Fix scripts
├── update_vehicle_mappings.py  # Main vehicle update script
├── PROJECT_DOCUMENTATION.md    # Complete documentation
├── vehicles_sample.json        # Example JSON format
└── README.md                   # This file
```

## Common Issues

**SKUs not showing in admin:**
- Run: sync_skus_auto.py
- Then: Regenerate product lookup tables

**Wrong parts for vehicles:**
- Update: wp_sku_vin_mapping via JSON
- Run: update_vehicle_mappings.py vehicles.json

**Admin counts don't match frontend:**
- VIN mapping vs taxonomy mismatch
- Run: sync_vehicles_taxonomy.py

**Variable products show no SKU:**
- Normal! Check Variations tab, not Inventory tab

## Performance

- Sync speed: ~1,400 products/second
- Batch size: 500 rows
- Total products: 8,315+
- Total VIN mappings: 25,646

## Contact Info

- Site: maxusvanparts.acstestweb.co.uk
- Database: maximport (MySQL via WAMP)
- Python: 3.12.8

---
Last updated: March 5, 2026
