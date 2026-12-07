import sqlite3

conn = sqlite3.connect('todo.db') 
cursor = conn.cursor()

cursor.execute("PRAGMA table_info(suggestions);")

for row in cursor.fetchall():
    print(row)

conn.close()
