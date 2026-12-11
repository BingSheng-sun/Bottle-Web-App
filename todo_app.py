import sqlite3
from bottle import Bottle, redirect, request, response, static_file, template, abort
from datetime import datetime, timezone
from users_app import get_current_user
from tools.beijing_time import get_period_start, format_beijing_time


todo_app = Bottle()


# TODO list page
@todo_app.route('/')
def todo_list():
    user = get_current_user()
    is_admin = user is not None and user[2] == "admin"

    connection = sqlite3.connect("todo.db")

    pending_rows = connection.execute(
            "SELECT id, task, created_at FROM todo WHERE status = 1 AND deleted_at IS NULL ORDER BY id"
            ).fetchall()

    completed_rows = connection.execute(
            "SELECT id, task, completed_at FROM todo WHERE status = 0 AND deleted_at is NULL ORDER BY id DESC"
            ).fetchall()

    recent_rows = connection.execute(
            "SELECT id, task, completed_at, article_url FROM todo WHERE status = 0 AND deleted_at is NULL AND completed_at IS NOT NULL ORDER BY completed_at DESC LIMIT 3"
            ).fetchall()

    history_rows = connection.execute(
            """
            SELECT id, task, completed_at, article_url
            FROM todo
            WHERE status = 0
              AND completed_at IS NOT NULL
              AND article_url IS NOT NULL
              AND id NOT IN(
                SELECT id
                FROM todo
                WHERE status = 0
                  AND completed_at IS NOT NULL
                  AND deleted_at IS NULL
                ORDER BY completed_at DESC
                LIMIT 3
              )
              AND deleted_at IS NULL
            ORDER BY RANDOM()
            LIMIT 5
            """
            ).fetchall()

    connection.close()

    return template(
            './templates/todo.html',
            pending_rows=pending_rows,
            completed_rows=completed_rows,
            is_admin=is_admin,
            recent_rows=recent_rows,
            history_rows=history_rows,
            format_beijing_time= format_beijing_time,
            user=user,
            )

# add a new task or accepted a new task also need to insert something
def insert_task(connection, task):
    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    connection.execute(
        "INSERT INTO todo (task, status, created_at) VALUES (?, ?, ?)",
        (task, 1, created_at),
    )

# only the admin user can add a new task
@todo_app.route("/admin/new", method='POST')
@todo_app.route("/admin/new", method='GET')
def new_item():
    user = get_current_user()
    if user is None:
        return redirect("/user/login")

    if user[2] != "admin":
        return abort(404, "This page are not exist")

    if request.method == "POST":
        new_task = request.forms.get('task', '').strip()

        if not new_task:
            return "Task cannot be empty"

        connection = sqlite3.connect("todo.db")

        insert_task(connection, new_task)

        connection.commit()
        connection.close()

        return redirect("/todo/")

    return template('./templates/new.html', user=user)

# when a custumer user (or the admin user) want a new article,
# he/she can suggest a new task
@todo_app.route("/new", method="GET")
def new_entry():
    user = get_current_user()

    if user is None:
        return redirect("/user/login")

    else:
        return template("./templates/suggestion.html", user=user)
    
# add a suggestion
@todo_app.route("/suggestions", method="POST")
def submit_suggestion():
    user = get_current_user()

    if user is None:
        return redirect("/user/login")

    content = request.forms.get("content", "").strip()
    if len(content) > 500:
        return "Sorry, the content length must be less than 501 characters"

    if not content:
        return "Suggestion cannot be empty"

    now = datetime.now(timezone.utc)
    created_at = now.isoformat(timespec="seconds")
    period_start = get_period_start(now)
    period_start_utc = period_start.astimezone(timezone.utc).isoformat(timespec="seconds")

    connection = sqlite3.connect("todo.db")

    connection.execute("BEGIN IMMEDIATE")

    # check the same suggestion aren't exists
    duplicate = connection.execute(
            """
            SELECT id, user_id
            FROM suggestions
            WHERE content = ?
            LIMIT 1
            """,
            (content,),
            ).fetchone()

    if duplicate is not None:
        connection.rollback()
        connection.close()
        if duplicate[1] == user[0]:
            return "You have already suggested"
        return "This suggestion already exists"

    submitted = connection.execute(
            """
            SELECT id
            FROM suggestions
            WHERE user_id = ? AND created_at >= ?
            LIMIT 1
            """,
            (user[0], period_start_utc),
            ).fetchone()

    if submitted is not None:
        connection.rollback()
        connection.close()
        return "You can submit one suggestion only in one day. Please wait until 10:00 Beijing time."

    connection.execute(
            "INSERT INTO suggestions (user_id, content, created_at) VALUES (?, ?, ?)",
            (user[0], content, created_at),
            )

    connection.commit()
    connection.close()

    return redirect("/todo/suggestions/thanks", code=303)



# thank you, my friend
# maybe I should add the interface for admin to check the suggestions
@todo_app.route("/suggestions/thanks", method="GET")
def suggestion_thanks():
    user = get_current_user()

    is_admin = user is not None and user[2] == "admin"
    if is_admin:
        connection = sqlite3.connect("todo.db")

        rows = connection.execute(
                "SELECT id, user_id, content, created_at, feedback FROM suggestions WHERE status == 'pending' ORDER BY id"
                ).fetchall()
        history_rows = connection.execute(
                "SELECT id, user_id, content, status, created_at, feedback FROM suggestions WHERE status != 'pending' ORDER BY id"
                ).fetchall()

        connection.close()

        return template("./templates/suggestion_thanks.html", rows=rows, history_rows=history_rows, format_beijing_time=format_beijing_time, user=user)

    return template("./templates/suggestion_success.html", user=user)

# admin can handle the suggestions
@todo_app.route("/suggestions/handle/<no:int>", method="GET")
@todo_app.route("/suggestions/handle/<no:int>", method="POST")
def handle_suggestion(no):
    user = get_current_user()

    if user is None or user[2] != "admin":
        return abort(404, "Sorry, this page doesn't exist")

    connection = sqlite3.connect("todo.db")
    suggestion = connection.execute(
            "SELECT content, status FROM suggestions WHERE id = ?",
            (no,),
            ).fetchone()

    if suggestion is None:
        connection.close()
        return "This suggestion are not exist"

    if request.method == "POST":
        new_task = request.forms.get("content", "").strip()
        if not new_task:
            connection.close()
            return "Content shouldn't be empty"

        new_status = request.forms.get("status", "")
        if new_status not in ("pending", "accepted", "rejected"):
            connection.close()
            return "Invalid status"

        feedback = request.forms.get("feedback", "").strip()

        # try to capture function error and take necessary actions to protect database
        try:
            cursor = connection.execute(
                    "UPDATE suggestions SET status = ?, feedback= ? WHERE id = ? AND status='pending'",
                    (new_status, feedback, no,),
                    )
            if cursor.rowcount == 0:
                return "Suggestion has already been handled"

            if new_status == "accepted":
                insert_task(connection, new_task)

            connection.commit()
        except sqlite3.Error:
            connection.rollback()
            return "Failed to handle suggestion"
        finally:
            connection.close()

        return redirect("/todo/suggestions/thanks")

    connection.close()
    return template(
        "./templates/suggestion_handle.html",
        user=user,
        no=no,
        content=suggestion[0],
        status=suggestion[1]
    )


# only admin user can edit task
@todo_app.route("/admin/edit/<no:int>", method="POST")
@todo_app.route("/admin/edit/<no:int>", method="GET")
def edit_item(no):
    user = get_current_user()

    if user is None or user[2] != "admin":
        return abort(404, "Sorry, this page doesn't exist")

    if request.method == "POST":
        new_task = request.forms.get("task", "").strip()
        article_url = request.forms.get("article_url", "").strip() or None

        if not new_task:
            return "Task shouldn't be empty"

        new_status = request.forms.get("status", "")
        if new_status == "open":
            new_status = 1
        elif new_status == "closed": new_status = 0

        else:
            return "Invalid status"

        connection = sqlite3.connect("todo.db")

        old_row = connection.execute(
                "SELECT status, completed_at FROM todo WHERE id = ?",
                (no,),
                ).fetchone()

        if old_row is None:
            connection.close()
            return "This task are not exist"

        if new_status == 0 and old_row[0] == 1:
            completed_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        elif new_status == 1 and old_row[0] == 0:
            completed_at = None
        else:
            completed_at = old_row[1]

        cursor = connection.execute(
            "UPDATE todo SET task = ?, status = ?, article_url = ?, completed_at = ? WHERE id = ?",
            (new_task, new_status, article_url, completed_at, no),
        )
        connection.commit()
        connection.close()

        if cursor.rowcount == 0:
            return "Task not found"

        return redirect("/todo/")

    connection = sqlite3.connect("todo.db")
    row = connection.execute(
        "SELECT task, status, article_url FROM todo WHERE id = ?",
        (no,),
    ).fetchone()
    connection.close()

    if row is None:
        return "Task not found"

    return template(
        "./templates/edit.html",
        user=user,
        no=no,
        task=row[0],
        status=row[1],
        article_url=row[2],
    )


# return the static file should be use
@todo_app.route('/static/<filepath:path>')
def serve_static(filepath):
    return static_file(
        filepath,
        root='/home/admin/codex-domain/PYTHON/Bottle_Project/static',
    )


# return the todo json metadata
@todo_app.route("/json/<no:int>")
def json_item(no):
    connection = sqlite3.connect("todo.db")
    row = connection.execute(
        "SELECT id, task, status FROM todo WHERE id = ? AND deleted_at IS NULL",
        (no,),
    ).fetchone()
    connection.close()

    if row is None:
        response.status = 404
        return {"error": "This task are not exist"}

    return {
        "id": row[0],
        "task": row[1],
        "status": row[2],
    }

# only the admin user can delete tasks
@todo_app.route("/admin/delete/<no:int>", method="POST")
def delete_todo(no):
    user = get_current_user()

    if user is None or user[2] != "admin":
        return abort(404)

    connection = sqlite3.connect("todo.db")
    now = datetime.now(timezone.utc).isoformat(timespec = "seconds")

    cursor = connection.execute(
            "UPDATE todo SET deleted_at = ? WHERE id = ?",
            (now, no,),
            )

    connection.commit()
    connection.close()

    if cursor.rowcount == 0:
        response.status = 404
        return {"error": "Task not found"}

    return redirect("/todo/")

# todo error 404
# but I think this message should be put in the home.py, maybe
@todo_app.error(404)
def error404(error):
    return "Sorry, this page does not exist"
