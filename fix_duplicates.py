"""
Find and fix duplicate meta_id entries
"""
import mysql.connector

DB_CONFIG = {
    'host': 'localhost',
    'database': 'maximport',
    'user': 'root',
    'password': ''
}

connection = mysql.connector.connect(**DB_CONFIG)
cursor = connection.cursor(dictionary=True)

print("="*80)
print("FINDING DUPLICATE meta_id VALUES")
print("="*80)

# Find duplicate meta_ids
cursor.execute("""
    SELECT meta_id, COUNT(*) as count 
    FROM wp_postmeta 
    GROUP BY meta_id 
    HAVING COUNT(*) > 1
    ORDER BY count DESC, meta_id
    LIMIT 20
""")

duplicates = cursor.fetchall()
print(f"\nFound {len(duplicates)} duplicate meta_id values")

if duplicates:
    print("\nFirst 10 duplicates:")
    for dup in duplicates[:10]:
        print(f"  meta_id {dup['meta_id']}: {dup['count']} occurrences")
    
    # Get details of one duplicate
    first_dup_id = duplicates[0]['meta_id']
    cursor.execute("""
        SELECT * FROM wp_postmeta 
        WHERE meta_id = %s
    """, (first_dup_id,))
    
    print(f"\nDetails of duplicate meta_id {first_dup_id}:")
    for row in cursor.fetchall():
        print(f"  post_id: {row['post_id']}, meta_key: {row['meta_key']}, meta_value: {str(row['meta_value'])[:50]}")

# Check for meta_id = 0
cursor.execute("SELECT COUNT(*) as count FROM wp_postmeta WHERE meta_id = 0")
zero_count = cursor.fetchone()
print(f"\nRows with meta_id = 0: {zero_count['count']}")

if zero_count['count'] > 0:
    print("\n⚠️  This is the problem! meta_id = 0 should not exist.")
    print("These are likely from the failed sync attempts.")
    print("\nDeleting rows with meta_id = 0...")
    
    cursor.execute("DELETE FROM wp_postmeta WHERE meta_id = 0")
    connection.commit()
    deleted = cursor.rowcount
    print(f"✓ Deleted {deleted} rows with meta_id = 0")

cursor.close()
connection.close()

print("\n" + "="*80)
print("After fixing duplicates, run: python repair_table.py")
print("="*80)
