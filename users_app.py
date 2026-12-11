from bottle import Bottle, template, request, redirect, response

import sqlite3

from datetime import datetime, timezone

from auth_utils import hash_password, verify_password

import os

from tools.beijing_time import format_beijing_time

users_app = Bottle()

# 测试代码
COOKIE_SECRET = os.environ["TODO_COOKIE_SECRET"]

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

        response.set_cookie(
                "user_id",
                str(row[0]),
                secret=COOKIE_SECRET,
                httponly=True,
                path="/",
                )

        return redirect("/user/me")

    return template("./templates/login.html", user=get_current_user())

# logout you account
@users_app.route("/logout", method="GET")
def logout():
    response.delete_cookie("user_id", path="/")
    return redirect("/user/login")

def get_current_user():
    user_id = request.get_cookie(
            "user_id",
            secret=COOKIE_SECRET,
            )

    if user_id is None:
        return None

    connection = sqlite3.connect("users.db")
    row = connection.execute(
            "SELECT id, username, role FROM users WHERE id = ?",
            (user_id,),
            ).fetchone()
    connection.close()

    if row is None:
        return None

    return row

@users_app.route("/me", method="GET")
def me():
    user = get_current_user()

    if user is None:
        return "Not logged in"

    connection = sqlite3.connect("todo.db")
    suggestions = connection.execute(
            """
            SELECT content, status, feedback, created_at
            FROM suggestions
            WHERE user_id = ?
            ORDER BY id DESC
            """,
            (user[0],),
            ).fetchall()
    connection.close()

    return template(
            "./templates/user_me.html",
            user=user,
            suggestions=suggestions,
            format_beijing_time=format_beijing_time,
            )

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
    return template("./templates/register.html", user=get_current_user())
