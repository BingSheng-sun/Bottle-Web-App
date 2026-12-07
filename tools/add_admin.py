import sqlite3
import os
from datetime import datetime, timezone

from auth_utils import hash_password

user_id = 326
username = "XinYuan"
password_hash = hash_password(os.environ["ADMIN_PASSWORD"])
created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

connection = sqlite3.connect("users.db")

cursor = connection.execute(
        """
        INSERT INTO users (id, username, password_hash, role, created_at) VALUES (?, ?, ?, ?, ?)
        """,
        (user_id, username, password_hash, "admin", created_at),
        )

print(cursor.rowcount)

connection.commit()
connection.close()
