"""Quick check of table status"""
import mysql.connector

DB_CONFIG = {
    'host': 'localhost',
    'database': 'maximport',
    'user': 'root',
    'password': ''
}

connection = mysql.connector.connect(**DB_CONFIG)
cursor = connection.cursor(dictionary=True)

cursor.execute("SHOW CREATE TABLE wp_postmeta")
result = cursor.fetchone()
create_statement = result['Create Table']

if 'AUTO_INCREMENT' in create_statement:
    print("✓ AUTO_INCREMENT is now present in table structure!")
    
    cursor.execute("SHOW TABLE STATUS LIKE 'wp_postmeta'")
    status = cursor.fetchone()
    print(f"✓ Auto_increment value: {status['Auto_increment']}")
else:
    print("✗ AUTO_INCREMENT still missing")

cursor.close()
connection.close()
