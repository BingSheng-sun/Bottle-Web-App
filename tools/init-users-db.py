import sqlite3

connection = sqlite3.connect("users.db")

connection.execute(
        """
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'customer'
                CHECK (role IN ('admin', 'customer')),
            created_at TEXT NOT NULL
        )
        """
        )

connection.commit()
connection.close()

print("users.db initialized")
