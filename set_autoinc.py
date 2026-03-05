"""Set AUTO_INCREMENT value"""
import mysql.connector

DB_CONFIG = {
    'host': 'localhost',
    'database': 'maximport',
    'user': 'root',
    'password': ''
}

connection = mysql.connector.connect(**DB_CONFIG)
cursor = connection.cursor()

# Get max meta_id
cursor.execute("SELECT MAX(meta_id) FROM wp_postmeta")
max_id = cursor.fetchone()[0]
new_auto = max_id + 1

print(f"Current max meta_id: {max_id}")
print(f"Setting AUTO_INCREMENT to: {new_auto}")

cursor.execute(f"ALTER TABLE wp_postmeta AUTO_INCREMENT = {new_auto}")
connection.commit()

print(f"✓ Done!")

# Verify
cursor.execute("SHOW TABLE STATUS LIKE 'wp_postmeta'")
result = cursor.fetchone()
print(f"✓ Table AUTO_INCREMENT value is now: {result[10]}")

cursor.close()
connection.close()
