"""
Fix wp_postmeta table by adding AUTO_INCREMENT back
"""
import mysql.connector

DB_CONFIG = {
    'host': 'localhost',
    'database': 'maximport',
    'user': 'root',
    'password': ''
}

connection = mysql.connector.connect(**DB_CONFIG)
cursor = connection.cursor()

print("="*80)
print("FIXING wp_postmeta TABLE - Adding AUTO_INCREMENT")
print("="*80)

# Get max meta_id first
cursor.execute("SELECT MAX(meta_id) as max_id FROM wp_postmeta")
result = cursor.fetchone()
max_id = result[0] if result[0] else 0
print(f"\nCurrent max meta_id: {max_id}")
new_auto = max_id + 1

print("\nModifying meta_id column to add AUTO_INCREMENT...")
print("This may take a moment...")

try:
    cursor.execute("""
        ALTER TABLE wp_postmeta 
        MODIFY COLUMN meta_id bigint unsigned NOT NULL AUTO_INCREMENT
    """)
    connection.commit()
    print("✓ AUTO_INCREMENT added to meta_id column")
    
    # Set the AUTO_INCREMENT starting value
    cursor.execute(f"ALTER TABLE wp_postmeta AUTO_INCREMENT = {new_auto}")
    connection.commit()
    print(f"✓ AUTO_INCREMENT value set to {new_auto}")
    
except Exception as e:
    print(f"✗ Error: {e}")
    cursor.close()
    connection.close()
    exit()

# Verify
cursor.execute("SHOW TABLE STATUS LIKE 'wp_postmeta'")
status = cursor.fetchone()
print(f"\nVerification - Auto_increment value: {status[10]}")

cursor.close()
connection.close()

print("\n" + "="*80)
print("TABLE FIXED!")
print("Now run: python fix_autoinc.py")
print("="*80)
