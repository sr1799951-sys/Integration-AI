
import sqlite3

connection = sqlite3.connect("instance/kavach.db")
cursor = connection.cursor()

cursor.execute("SELECT COUNT(*) FROM complaints")
count = cursor.fetchone()[0]

print("Total existing complaints:", count)

cursor.execute("""
    SELECT id, complaint_ref, status
    FROM complaints
""")

records = cursor.fetchall()

print("\nExisting complaint records:")

for record in records:
    print(record)

connection.close()
