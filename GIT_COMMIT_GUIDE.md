# Git Commit Guide

## Files Ready to Commit

### Documentation (Priority 1)
```bash
git add PROJECT_DOCUMENTATION.md
git add README.md
git add requirements.txt
git add .gitignore
```

### Main Scripts (Priority 2)
```bash
# SKU sync
git add sync_skus_auto.py

# Vehicle management
git add update_vehicle_mappings.py
git add sync_vehicles_taxonomy.py
git add vehicles_sample.json

# Status and diagnostics
git add system_status.py
git add check_specific.py
git add check_variations.py
git add check_simple_products.py
```

### Analysis Scripts (Priority 3)
```bash
git add analyze_vehicle_mapping.py
git add analyze_vehicles_taxonomy.py
git add analyze_sku.py
```

### Fix Scripts (Priority 4)
```bash
git add fix_duplicates.py
git add repair_table.py
git add set_autoinc.py
```

### All at Once
```bash
git add *.py *.md *.json *.txt .gitignore
git commit -m "Complete WooCommerce SKU and vehicle compatibility system

- Fixed SKU visibility issue (8,315+ products synced)
- Repaired wp_postmeta table structure (AUTO_INCREMENT)
- Documented vehicle compatibility system (VIN mapping + taxonomy)
- Created scripts for vehicle mapping updates from JSON
- Added comprehensive documentation and status tools

Key features:
- sync_skus_auto.py: Extract and sync SKUs from product slugs
- update_vehicle_mappings.py: Update vehicle compatibility from JSON
- sync_vehicles_taxonomy.py: Sync VIN mapping to taxonomy
- system_status.py: Quick health check of entire system
- Complete documentation in PROJECT_DOCUMENTATION.md"

git push origin main
```

## Exclude from Git (Already in .gitignore)

These should NOT be committed:
- `.venv/` - Virtual environment
- `__pycache__/` - Python cache
- `*.sql` - Database backups
- `context.txt` - Work notes
- `bugs.txt` - Issue tracking
- `.env` - Credentials

## After Pulling on New Machine

```bash
git clone <your-repo-url>
cd wpimportcollection

# Setup environment
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt

# Test connection
.\.venv\Scripts\python.exe system_status.py
```

## Current System Status

✅ **SKU System:**
- All 6,800 products have SKUs
- 24,468 variations have SKUs
- Table structure healthy

⚠️ **Vehicle System:**
- VIN mapping active: 25,646 mappings across 18 vehicles
- Taxonomy mostly empty: Only eDeliver 3 has 1,839 products
- **Action needed:** Provide JSON to sync vehicle mappings

## Next Steps

1. **Commit and push** this work
2. **Pull on laptop**
3. **Provide JSON** with desired vehicle→parts mappings
4. **Run:** `update_vehicle_mappings.py vehicles.json`
5. **Optionally run:** `sync_vehicles_taxonomy.py` to sync taxonomy counts

---
Created: March 5, 2026
