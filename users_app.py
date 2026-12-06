from bottle import Bottle, template, request, redirect

import sqlite3

from datetime import datetime, timezone

from auth_utils import hash_password, verify_password

users_app = Bottle()

@users_app.route("/login", method="POST")
@users_app.route("/login", method="GET")
def login():
    if request.method == "POST":
        username = request.forms.get("username", "").strip()
        password = request.forms.get("password", "")

        if not username or not password:
            return "Username and Password are required"

        connection = sqlite3.connect("users.db")
        row = connection.execute(
                """
                SELECT id, password_hash, role
                FROM users
                WHERE username = ?
                """,
                (username,),
                ).fetchone()
        connection.close()

        if row is None:
            return "Invalid username or password"

        if not verify_password(password, row[1]):
            return "Invalid username or password"

        return f"Login success: user_id={row[0]}, role={row[2]}"

    return template("./templates/login.html")

@users_app.route("/register", method="GET")
@users_app.route("/register", method="POST")
def register():
    if request.method == "POST":
        username = request.forms.get("username", "").strip()
        password = request.forms.get("password", "")

        if not username or not password:
            return "Username and Password are required"

        password_hash = hash_password(password)
        created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

        connection = sqlite3.connect("users.db")

        try:
            connection.execute(
                    """
                    INSERT INTO users
                        (username, password_hash, created_at)
                    VALUES (?, ?, ?)
                    """,
                    (username, password_hash, created_at),
                    )
            connection.commit()
        except sqlite3.IntegrityError:
            connection.close()
            return "Username already exists"
        finally:
            connection.close()

        return redirect("/user/login")
    return template("./templates/register.html")
