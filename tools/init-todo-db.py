import sqlite3

connection = sqlite3.connect("todo.db")

connection.execute(
        """
        CREATE TABLE IF NOT EXISTS todo(
            id INTEGER PRIMARY KEY,
            task TEXT NOT NULL,
            status INTEGER NOT NULL
        )
        """
)

connection.execute(
        """
        CREATE TABLE IF NOT EXISTS suggestions(
            id INTEGER PRIMARY KEY,
            user_id INTEGER NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending'
                CHECK (status IN ('pending', 'accepted', 'rejected'))
        )
        """
        )

connection.commit()
connection.close()

print("todo.db initialized")
