import sqlite3

connection = sqlite3.connect("todo.db")

columns = {
        row[1]
        for row in connection.execute("PRAGMA table_info(todo)")
        }

if "created_at" not in columns:
    connection.execute(
            "ALTER TABLE todo ADD COLUMN created_at TEXT"
            )

if "completed_at" not in columns:
    connection.execute(
            "ALTER TABLE todo ADD COLUMN completed_at TEXT"
            )

if "article_url" not in columns:
    connection.execute(
            "ALTER TABLE todo ADD COLUMN article_url TEXT"
            )

if "deleted_at" not in columns:
    connection.execute(
            "ALTER TABLE todo ADD COLUMN deleted_at TEXT"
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

suggestion_columns = {
        row[1]
        for row in connection.execute("PRAGMA table_info(suggestions)")
        }

if "feedback" not in suggestion_columns:
    connection.execute(
            "ALTER TABLE suggestions ADD COLUMN feedback TEXT"
            )

connection.commit()
connection.close()

print("todo table migrated")
