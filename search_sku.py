"""
Search for specific SKU "B00004151" everywhere
"""
import mysql.connector
from mysql.connector import Error

DB_CONFIG = {
    'host': 'localhost',
    'database': 'maximport',
    'user': 'root',
    'password': ''
}

def connect_db():
    try:
        connection = mysql.connector.connect(**DB_CONFIG)
        return connection
    except Error as e:
        print(f"Error: {e}")
        return None

def search_everywhere(sku):
    print(f"Searching for SKU: {sku}")
    print("="*80)
    
    connection = connect_db()
    if not connection:
        return
    
    try:
        cursor = connection.cursor(dictionary=True)
        
        # Get all tables
        cursor.execute("SHOW TABLES")
        tables = [list(t.values())[0] for t in cursor.fetchall()]
        
        found_count = 0
        
        for table in tables:
            try:
                # Get columns
                cursor.execute(f"DESCRIBE {table}")
                columns = [col['Field'] for col in cursor.fetchall()]
                
                # Search each column
                for column in columns:
                    try:
                        query = f"SELECT * FROM {table} WHERE `{column}` LIKE %s"
                        cursor.execute(query, (f'%{sku}%',))
                        results = cursor.fetchall()
                        
                        if results:
                            found_count += len(results)
                            print(f"\n*** FOUND in {table}.{column} ***")
                            print(f"Matches: {len(results)}")
                            for i, row in enumerate(results[:3]):
                                print(f"\nMatch {i+1}:")
                                for key, value in row.items():
                                    value_str = str(value)[:100] if value else "NULL"
                                    print(f"  {key}: {value_str}")
                    except Error:
                        pass
            except Error:
                pass
        
        print(f"\n{'='*80}")
        print(f"Total matches found: {found_count}")
        
        cursor.close()
    finally:
        if connection:
            connection.close()

if __name__ == "__main__":
    # Search for the SKU from product 224476
    search_everywhere("B00004151")
    
    print("\n" + "="*80)
    print("Also searching for product ID 224476 references...")
    print("="*80)
    search_everywhere("224476")
