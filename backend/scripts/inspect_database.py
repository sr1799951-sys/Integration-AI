
import sqlite3

connection = sqlite3.connect("instance/kavach.db")

cursor = connection.cursor()

# Display existing tables
cursor.execute("""
    SELECT name
    FROM sqlite_master
    WHERE type='table'
""")

tables = cursor.fetchall()

print("Existing database tables:")

for table in tables:
    print("\nTable:", table[0])

    cursor.execute(f"PRAGMA table_info({table[0]})")

    for column in cursor.fetchall():
        print(column[1], "-", column[2])

connection.close()
