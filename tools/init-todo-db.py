import sqlite3

connection = sqlite3.connect("todo.db")

connection.execute(
        """
        CREATE TABLE todo(
            id INTEGER PRIMARY KEY,
            task TEXT NOT NULL,
            status INTEGER NOT NULL
        )
        """
)

tasks = [
        ("学习 Bottle 路由", 1),
        ("理解 SimpleTemplate", 1),
        ("接入 SQLite", 0),
        ("添加新任务表单", 0),
]

connection.executemany(
        "INSERT INTO todo (task, status) VALUES (?, ?)",
        tasks,
        )

connection.commit()
connection.close()

print("todo.db initialized")
