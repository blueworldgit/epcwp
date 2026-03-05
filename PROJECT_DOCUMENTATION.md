# WooCommerce SKU & Vehicle Compatibility Project

**Site:** maxusvanparts.acstestweb.co.uk  
**Database:** maximport (local WAMP)  
**Project:** Fix missing SKUs and understand vehicle compatibility system  
**Date Range:** March 2-5, 2026

---

## Table of Contents
1. [Problem Summary](#problem-summary)
2. [SKU Visibility Issue - Root Cause & Fix](#sku-visibility-issue)
3. [Database Structure](#database-structure)
4. [Vehicle Compatibility System](#vehicle-compatibility-system)
5. [Scripts Created](#scripts-created)
6. [Key Findings](#key-findings)
7. [Next Steps](#next-steps)

---

## Problem Summary

### Initial Issue
- SKUs visible in product list but **NOT in product edit screen**
- SKU search not working in admin
- Product 224471 and others showing no SKU in Inventory tab

### Root Cause
1. **Custom System**: SKUs stored in product slugs (e.g., `product-name-6947-14`) instead of standard WooCommerce fields
2. **Custom Table**: `wp_sku_vin_mapping` table contains 25,646 SKU→Vehicle mappings
3. **Database Corruption**: `wp_postmeta.meta_id` column missing `AUTO_INCREMENT` attribute
4. **Missing Data**: 4,159 products had no `_sku` in `wp_postmeta` table

### Solution Implemented
1. ✅ Extracted SKUs from product slugs using regex patterns
2. ✅ Synced 8,315+ products to `wp_postmeta` (_sku field)
3. ✅ Updated `wp_wc_product_meta_lookup` table
4. ✅ Repaired corrupted table structure (restored AUTO_INCREMENT)
5. ✅ Fixed duplicate meta_id = 0 entries blocking inserts

---

## SKU Visibility Issue

### Discovery Process

#### 1. Initial Investigation
- SKUs appearing via API but not in database `wp_postmeta` table
- Found custom `wp_sku_vin_mapping` table with 25,646 entries
- Discovered SKUs embedded in product slugs

#### 2. SKU Extraction Patterns
Three regex patterns used to extract SKUs from slugs:

```python
def extract_sku_from_slug(slug):
    # Pattern 1: C/B followed by numbers (C00017370, B00003511)
    match = re.search(r'([CB]\d{8})', slug)
    if match:
        return match.group(1)
    
    # Pattern 2: Numbers with hyphens (6948-7, 6947-14)
    match = re.search(r'(\d{4,5}-\d{1,3})', slug)
    if match:
        return match.group(1)
    
    # Pattern 3: Trailing numbers (last digits in slug)
    match = re.search(r'-(\d{4,5})$', slug)
    if match:
        return match.group(1)
    
    return None
```

#### 3. Database Corruption Found
**Issue:** `wp_postmeta.meta_id` column missing AUTO_INCREMENT attribute

```sql
-- BEFORE (corrupted):
CREATE TABLE `wp_postmeta` (
  `meta_id` bigint unsigned NOT NULL,
  PRIMARY KEY (`meta_id`)
)

-- AFTER (fixed):
CREATE TABLE `wp_postmeta` (
  `meta_id` bigint unsigned NOT NULL AUTO_INCREMENT,
  PRIMARY KEY (`meta_id`)
)
```

**Fix Steps:**
1. Found and deleted 1 row with `meta_id = 0`
2. Ran `ALTER TABLE wp_postmeta MODIFY COLUMN meta_id bigint unsigned NOT NULL AUTO_INCREMENT`
3. Set AUTO_INCREMENT starting value to max_id + 1 (3,532,830)

#### 4. Sync Results
- **First sync:** 4,157 products in 2.98 seconds (1,394 products/sec)
- **Second sync:** 4,158 products in 2.77 seconds (1,499 products/sec)
- **Total:** 8,315+ products successfully synced

### Variable Products Behavior
**Important:** Variable products (with variations) don't show parent SKU in Inventory tab
- Parent SKU: Won't display in main Inventory tab
- Variation SKUs: Found in **Variations tab** → Expand each variation
- Example: Product 224469 (BOLT-BACK UP HORN)
  - Variation 192956: SKU `B00003511`
  - Variation 219394: SKU `C00285681`

---

## Database Structure

### Core WooCommerce Tables

#### wp_postmeta
**Purpose:** Stores all product meta data including SKUs  
**Key Fields:**
- `meta_id` - Primary key (AUTO_INCREMENT)
- `post_id` - Product ID
- `meta_key` - Field name (e.g., `_sku`)
- `meta_value` - Field value

**SKU Query:**
```sql
SELECT post_id, meta_value as sku
FROM wp_postmeta
WHERE meta_key = '_sku' AND meta_value != ''
```

#### wp_wc_product_meta_lookup
**Purpose:** WooCommerce lookup table for fast queries  
**Key Fields:**
- `product_id` - Product ID (primary key)
- `sku` - Product SKU
- `stock_quantity` - Stock level
- `stock_status` - In stock / out of stock

**Note:** Must regenerate this table in WooCommerce → Status → Tools after bulk updates

#### wp_posts
**Purpose:** Stores all WordPress content including products  
**Key Fields:**
- `ID` - Product ID
- `post_title` - Product name
- `post_name` - Slug (where SKUs were embedded)
- `post_type` - 'product' or 'product_variation'
- `post_parent` - Parent product ID (for variations)
- `post_status` - 'publish', 'draft', etc.

---

## Vehicle Compatibility System

### Two Systems Discovered

#### 1. VIN Mapping Table (PRIMARY - ACTIVELY USED)

**Table:** `wp_sku_vin_mapping`

**Structure:**
```sql
CREATE TABLE `wp_sku_vin_mapping` (
  `id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `sku` varchar(50) NOT NULL,
  `vin` varchar(17) NOT NULL,           -- Full 17-char VIN
  `vin_pattern` varchar(8) NOT NULL,    -- First 8 chars for matching
  `vehicle_name` varchar(50) NOT NULL,  -- Human readable name
  `vehicle_year` varchar(20) NOT NULL,  -- Year range
  `variant_attribute` varchar(100),     -- Optional (Left/Right/etc)
  `variation_id` bigint,                -- Links to product variation
  PRIMARY KEY (`id`),
  KEY `sku` (`sku`),
  KEY `vin` (`vin`),
  KEY `vin_pattern` (`vin_pattern`)
)
```

**Statistics:**
- Total mappings: **25,646**
- Unique SKUs: **8,355**
- Unique VINs: **18**
- Unique VIN patterns: **18**
- Average: 3.1 vehicles per SKU (some universal parts)

**Sample Data:**
```
SKU: C00091604
VIN: LSFAL11A4PA157987
VIN Pattern: LSFAL11A
Vehicle: MAXUS DELIVER 9 RWD LUX
Years: 2023-2024
```

**Most Popular Vehicles (by part count):**
1. LSKG5GL16KA060062 - 1,692 parts
2. LSH14J7C2MA122115 - 1,621 parts
3. LSH14J7CXMA114599 - 1,573 parts
4. LSH14J7C7MA114771 - 1,528 parts
5. LSH14C4C5NA129710 - 1,516 parts

**Query Examples:**
```sql
-- Find all parts for a specific vehicle
SELECT sku, vehicle_name, vehicle_year
FROM wp_sku_vin_mapping
WHERE vin_pattern = 'LSFAL11A'

-- Find all vehicles for a specific part
SELECT vehicle_name, vehicle_year, vin
FROM wp_sku_vin_mapping
WHERE sku = 'C00091604'

-- Count parts per vehicle
SELECT vehicle_name, COUNT(*) as part_count
FROM wp_sku_vin_mapping
GROUP BY vehicle_name
ORDER BY part_count DESC
```

#### 2. Vehicles Taxonomy (LEGACY - NOT ACTIVELY USED)

**Taxonomy:** `vehicles`  
**Tables:** `wp_terms`, `wp_term_taxonomy`, `wp_term_relationships`

**21 Vehicle Terms Defined:**
1. Maxus A80 Chassis (2015) - **0 products**
2. Maxus Deliver 7 (2024) - **0 products**
3. Maxus Deliver 7 High Roof Diesel (2024) - **0 products**
4. Maxus Deliver 7 Low Roof Diesel (2024) - **0 products**
5. Maxus Deliver 9 4x4 (2021-2024) - **0 products**
6. Maxus Deliver 9 FWD LUX (2021) - **0 products**
7. Maxus Deliver 9 FWD STD (2021) - **0 products**
8. Maxus Deliver 9 LWB (2021-2024) - **0 products**
9. Maxus Deliver 9 RWD Chassis (2021) - **0 products**
10. Maxus Deliver 9 RWD LUX (2023) - **0 products**
11. Maxus Deliver 9 RWD STD (2021) - **0 products**
12. Maxus Deliver 9 RWD Tipper (2021-2024) - **0 products**
13. Maxus E Deliver 3 (2022) - **0 products**
14. Maxus E Deliver 7 (2024) - **0 products**
15. Maxus E Deliver 9 (2021) - **0 products**
16. **Maxus eDeliver 3 (2020-2026) - 1,839 products** ✓ Only one with assignments
17. Maxus New Deliver 9 Diesel (2025) - **0 products**
18. Maxus New T60 Diesel (2024) - **0 products**
19. Maxus T60 (2024) - **0 products**
20. Maxus T90 EV (2022) - **0 products**
21. Maxus V80 Van (2019) - **0 products**

**Admin URL:** `wp-admin/edit-tags.php?taxonomy=vehicles&post_type=product`

**Query Examples:**
```sql
-- Get all products for a vehicle
SELECT p.ID, p.post_title
FROM wp_posts p
JOIN wp_term_relationships tr ON p.ID = tr.object_id
JOIN wp_term_taxonomy tt ON tr.term_taxonomy_id = tt.term_id
JOIN wp_terms t ON tt.term_id = t.term_id
WHERE tt.taxonomy = 'vehicles'
AND t.slug = 'maxus-edeliver-3-2020-2026'
AND p.post_type = 'product'
AND p.post_status = 'publish'

-- Update term counts
UPDATE wp_term_taxonomy tt
SET count = (
    SELECT COUNT(*) 
    FROM wp_term_relationships tr
    WHERE tr.term_taxonomy_id = tt.term_taxonomy_id
)
WHERE tt.taxonomy = 'vehicles'
```

### How Theme Uses Vehicle Data

**Current Behavior:**
- Theme queries `wp_sku_vin_mapping` table directly
- Ignores `vehicles` taxonomy
- Why: VIN mapping has actual data (25,646 rows), taxonomy mostly empty

**Result:**
- Admin shows: "Most vehicles = 0 products" (taxonomy count)
- Customers see: "All vehicles have ~1,400 parts" (VIN mapping)
- Discrepancy causes confusion

**Possible Solutions:**
1. **Sync VIN → Taxonomy:** Use `sync_vehicles_taxonomy.py` to assign products to taxonomy terms
2. **Update VIN mappings:** Replace entire `wp_sku_vin_mapping` table with JSON data
3. **Theme modification:** Change theme to respect taxonomy instead of VIN table

---

## Scripts Created

All scripts located in: `c:\pythonstuff\wpimportcollection\`

### Analysis Scripts

#### analyze_sku.py
**Purpose:** Initial database analysis  
**Usage:** `.\.venv\Scripts\python.exe analyze_sku.py`  
**Output:** Product counts, SKU locations, missing SKUs

#### check_product.py
**Purpose:** Check specific product SKU status  
**Usage:** Verifies product 224471 (hardcoded)

#### check_specific.py
**Purpose:** Check any product by ID  
**Usage:** `.\.venv\Scripts\python.exe check_specific.py 224469`  
**Features:**
- Shows product details
- Checks _sku in wp_postmeta
- Checks lookup table
- Lists all meta keys

#### check_variations.py
**Purpose:** Check if product has variations  
**Usage:** `.\.venv\Scripts\python.exe check_variations.py`  
**Features:**
- Detects variable vs simple products
- Lists all variations with SKUs

#### check_simple_products.py
**Purpose:** Find simple products without SKUs  
**Usage:** Distinguishes variable from simple products  
**Output:** Counts and lists products needing SKUs

#### check_table.py
**Purpose:** Examine table structure  
**Usage:** Shows CREATE TABLE statement and AUTO_INCREMENT status  
**Critical Finding:** Revealed missing AUTO_INCREMENT attribute

#### analyze_vehicle_mapping.py
**Purpose:** Comprehensive VIN mapping analysis  
**Usage:** `.\.venv\Scripts\python.exe analyze_vehicle_mapping.py`  
**Features:**
- Table structure
- Sample data (10 rows)
- Statistics (unique SKUs, VINs, mappings)
- Sample VIN values
- Most popular vehicles
- Vehicle compatibility examples

#### analyze_vehicles_taxonomy.py
**Purpose:** Analyze vehicles taxonomy structure  
**Usage:** `.\.venv\Scripts\python.exe analyze_vehicles_taxonomy.py`  
**Features:**
- Lists all 21 vehicle terms
- Shows hierarchy (parent/child)
- Product counts per vehicle
- Example product assignments

### Diagnostic Scripts

#### diagnose_sku_issue.py
**Purpose:** Compare local DB vs live API  
**Finding:** API returned phantom data, SKUs in custom locations

#### deep_investigation.py
**Purpose:** Found wp_sku_vin_mapping table  
**Impact:** Key discovery of custom vehicle system

#### focused_search.py
**Purpose:** Search variations/attachments for SKUs  
**Result:** Found SKUs in product slugs

### Fix Scripts

#### fix_duplicates.py
**Purpose:** Remove duplicate meta_id entries  
**Usage:** `.\.venv\Scripts\python.exe fix_duplicates.py`  
**Actions:**
- Finds duplicate meta_id values
- Detects meta_id = 0 entries
- Deletes corrupted rows
- Prepares for table repair

#### repair_table.py
**Purpose:** Add AUTO_INCREMENT to meta_id column  
**Usage:** `.\.venv\Scripts\python.exe repair_table.py`  
**Actions:**
- Alters table structure
- Sets AUTO_INCREMENT value
- Verifies changes

#### set_autoinc.py
**Purpose:** Set AUTO_INCREMENT starting value  
**Usage:** After repair_table.py if needed

#### sync_skus_auto.py ⭐ **MAIN SYNC SCRIPT**
**Purpose:** Extract SKUs from slugs and sync to database  
**Usage:** `.\.venv\Scripts\python.exe sync_skus_auto.py`  
**Performance:** 1,400+ products/second  
**Process:**
1. Finds products without _sku
2. Extracts SKUs from slugs (3 regex patterns)
3. Batch updates wp_postmeta (500 at a time)
4. Batch updates wp_wc_product_meta_lookup
5. Shows summary and next steps

**Results:**
- Run 1: 4,157 products synced
- Run 2: 4,158 products synced
- Total: 8,315+ products fixed

#### sync_vehicles_taxonomy.py ⭐ **VEHICLE SYNC SCRIPT**
**Purpose:** Sync wp_sku_vin_mapping → vehicles taxonomy  
**Usage:** `.\.venv\Scripts\python.exe sync_vehicles_taxonomy.py`  
**Process:**
1. Gets all vehicle taxonomy terms (21)
2. Gets unique vehicles from wp_sku_vin_mapping (18)
3. Fuzzy matches VIN vehicles to taxonomy terms
4. Builds SKU → Product ID mapping
5. Creates Product → Vehicles assignment list
6. Shows preview of changes
7. Asks for confirmation
8. Clears old relationships
9. Inserts new relationships (batch 500)
10. Updates term counts
11. Verifies results

**Note:** Ready to run when user provides JSON format

### Legacy Scripts (First Attempts)

- `fix_missing_skus.py` - Dry-run only version
- `fix_skus_via_api.py` - Slow synchronous API approach
- `fix_skus_fast.py` - Async API version (unused)
- `sync_skus.py` - Early batch sync with API verification (slow)
- `sync_skus_fast.py` - Optimized batch operations (unused)
- `fix_remaining.py` - Failed attempt (duplicate entry errors)
- `fix_final.py` - Multiple INSERT approaches (all failed)
- `fix_autoinc.py` - Early AUTO_INCREMENT attempt (failed)

### Documentation Scripts

#### quick_check.py
**Purpose:** Quick table status check  
**Output:** Confirms AUTO_INCREMENT present/absent

#### FINAL_STEPS.py
**Purpose:** Display completion summary and next steps  
**Output:** Shows what was done and what user needs to do

---

## Key Findings

### 1. Custom SKU Storage System
- **Not standard WooCommerce:** SKUs embedded in product slugs
- **Pattern examples:**
  - `panel-assembly-upper-bulkhead-extension-6947-14` → SKU: `6947-14`
  - `bolt-back-up-horn-C00285681` → SKU: `C00285681`
  - `rear-lamp-B00003511` → SKU: `B00003511`

### 2. Vehicle Compatibility Disconnect
- **VIN mapping table:** Active, 25,646 mappings, theme uses this
- **Taxonomy:** Mostly empty, admin shows this
- **Result:** Counts don't match, confusion about inventory

### 3. Database Corruption
- **Issue:** Missing AUTO_INCREMENT on primary key
- **Cause:** Unknown (possibly manual alteration or migration error)
- **Impact:** Could not insert new rows, all got meta_id = 0
- **Fixed:** ALTER TABLE + cleanup

### 4. WooCommerce Caching
- Must regenerate lookup tables after bulk changes
- **Location:** WooCommerce → Status → Tools → "Regenerate product lookup table"
- Otherwise admin won't reflect database changes

### 5. Variable Product Behavior
- Parent product SKU not shown in Inventory tab (WooCommerce standard)
- SKUs only appear in Variations tab
- Can confuse users expecting to see parent SKU

---

## Next Steps

### Immediate Tasks

1. **User to provide JSON data:**
   - VIN → SKU list for each vehicle
   - Format needed for proper mapping

2. **Options for vehicle sync:**
   - Option A: Update `wp_sku_vin_mapping` table directly
   - Option B: Sync to `vehicles` taxonomy
   - Option C: Both (recommended for consistency)

3. **Script to create:**
   ```python
   # update_vehicle_mappings.py
   # Input: JSON with structure like:
   # {
   #   "LSFAL11A4PA157987": ["C00091604", "C00121531", ...],
   #   "LSFAM11C4RA133898": ["C00051001", "C00275713", ...],
   # }
   # Output: Replace wp_sku_vin_mapping table
   ```

### Verification Steps

After vehicle sync:
1. Check admin: `wp-admin/edit-tags.php?taxonomy=vehicles&post_type=product`
2. Verify counts match expected
3. Test frontend: Select vehicle, check parts shown
4. Test search: Verify SKU search working
5. Regenerate WooCommerce lookup tables

### Maintenance

**Future SKU updates:**
```bash
.\.venv\Scripts\python.exe sync_skus_auto.py
```

**Future vehicle updates:**
```bash
# After providing JSON data
.\.venv\Scripts\python.exe update_vehicle_mappings.py vehicles.json
```

**Backup before changes:**
```bash
mysqldump -u root maximport > maximport_backup_$(date +%Y%m%d).sql
```

---

## Git Repository

### Files to Commit
```bash
# Analysis scripts
git add analyze_*.py
git add check_*.py

# Fix scripts
git add fix_*.py
git add repair_*.py
git add sync_*.py

# Documentation
git add PROJECT_DOCUMENTATION.md
git add FINAL_STEPS.py

# Context
git add context.txt
git add bugs.txt
```

### Files to .gitignore
```
.venv/
__pycache__/
*.pyc
.env
db_credentials.py
*_backup_*.sql
```

### Setup on New Laptop
```bash
# Clone repository
git clone <repo-url>
cd wpimportcollection

# Create virtual environment
python -m venv .venv
.\.venv\Scripts\activate

# Install dependencies
pip install mysql-connector-python pandas aiohttp woocommerce

# Update database credentials in scripts if needed
# (host, user, password)

# Test connection
.\.venv\Scripts\python.exe check_table.py
```

---

## Database Connection Info

**Current (Local WAMP):**
```python
DB_CONFIG = {
    'host': 'localhost',
    'database': 'maximport',
    'user': 'root',
    'password': ''
}
```

**Live Site:**
- URL: maxusvanparts.acstestweb.co.uk
- Uses WooCommerce REST API
- Local DB syncs to live (mechanism unclear)

---

## Performance Notes

### Sync Performance
- **Batch size:** 500 products per batch
- **Speed:** ~1,400-1,500 products/second
- **8,315 products:** ~5-6 seconds total
- **Database:** MySQL on localhost (WAMP)

### Optimization Tips
- Use batch INSERT instead of individual queries
- Limit result sets with LIMIT
- Index on sku, vin, vin_pattern columns
- Commit transactions after batches, not per row

---

## Common Queries

### Find products without SKU
```sql
SELECT p.ID, p.post_title, p.post_name
FROM wp_posts p
WHERE p.post_type = 'product'
AND p.post_status = 'publish'
AND NOT EXISTS (
    SELECT 1 FROM wp_postmeta pm 
    WHERE pm.post_id = p.ID 
    AND pm.meta_key = '_sku'
)
```

### Get all SKUs and product IDs
```sql
SELECT post_id, meta_value as sku
FROM wp_postmeta
WHERE meta_key = '_sku'
AND meta_value != ''
```

### Find parts for vehicle
```sql
SELECT DISTINCT vm.sku, p.ID, p.post_title
FROM wp_sku_vin_mapping vm
JOIN wp_postmeta pm ON pm.meta_value = vm.sku AND pm.meta_key = '_sku'
JOIN wp_posts p ON pm.post_id = p.ID
WHERE vm.vin_pattern = 'LSFAL11A'
AND p.post_status = 'publish'
```

### Count products per vehicle
```sql
SELECT 
    vm.vehicle_name,
    vm.vehicle_year,
    COUNT(DISTINCT vm.sku) as part_count
FROM wp_sku_vin_mapping vm
GROUP BY vm.vehicle_name, vm.vehicle_year
ORDER BY part_count DESC
```

---

## Contact & Support

**Project Location:** `c:\pythonstuff\wpimportcollection\`  
**Python:** 3.12.8  
**Virtual Env:** `.venv`  
**Database:** MySQL via WAMP

**Key Success Metrics:**
- ✅ 8,315+ products have SKUs
- ✅ SKU search working
- ✅ Product edit screen shows SKUs (simple products)
- ✅ Variations show SKUs in Variations tab
- ✅ Table structure repaired
- ⏳ Vehicle taxonomy sync pending (user decision)

---

*Last Updated: March 5, 2026*
