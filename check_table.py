"""
Check wp_postmeta table structure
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
print("wp_postmeta TABLE STRUCTURE")
print("="*80)

cursor.execute("SHOW CREATE TABLE wp_postmeta")
create_table = cursor.fetchone()[1]
print("\n" + create_table)

print("\n" + "="*80)
print("DESCRIBE TABLE")
print("="*80)

cursor.execute("DESCRIBE wp_postmeta")
for row in cursor.fetchall():
    print(row)

print("\n" + "="*80)
print("TABLE STATUS")
print("="*80)

cursor.execute("SHOW TABLE STATUS LIKE 'wp_postmeta'")
status = cursor.fetchone()
print(f"Auto_increment value: {status[10]}")

cursor.close()
connection.close()
