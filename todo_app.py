import sqlite3
from bottle import Bottle, redirect, request, response, static_file, template, abort
from datetime import datetime, timezone
from users_app import get_current_user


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

    connection.close()

    return template(
            './templates/todo.html',
            pending_rows=pending_rows,
            completed_rows=completed_rows,
            is_admin=is_admin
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
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")

        if not new_task:
            return "Task cannot be empty"

        connection = sqlite3.connect("todo.db")
        connection.execute(
            "INSERT INTO todo (task, status, created_at) VALUES (?, ?, ?)",
            (new_task, 1, now),
        )
        connection.commit()
        connection.close()

        return redirect("/todo/")

    return template('./templates/new.html')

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

    if not content:
        return "Suggestion cannot be empty"

    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

    connection = sqlite3.connect("todo.db")

    row = connection.execute(
            "SELECT id FROM suggestions WHERE user_id = ? AND content = ? AND status = 'pending'",
            (user[0], content,),
            ).fetchone()

    if row is None:
        connection.execute(
                "INSERT INTO suggestions (user_id, content, created_at) VALUES (?, ?, ?)",
                (user[0], content, created_at),
                )

        connection.commit()
        connection.close()

        return redirect("/todo/suggestions/thanks", code=303)
    else:
        connection.close()
        return f"The same suggestion (id: {row[0]}) already exist"



# thank you, my friend
# maybe I should add the interface for admin to check the suggestions
@todo_app.route("/suggestions/thanks", method="GET")
def suggestion_thanks():
    user = get_current_user()

    is_admin = user is not None and user[2] == "admin"
    if is_admin:
        connection = sqlite3.connect("todo.db")

        rows = connection.execute(
                "SELECT id, user_id, content, created_at FROM suggestions WHERE status == 'pending' ORDER BY id"
                ).fetchall()

        return template("./templates/suggestion_thanks.html", rows=rows)

    return "Suggestion submitted"


# only admin user can edit task
@todo_app.route("/admin/edit/<no:int>", method="POST")
@todo_app.route("/admin/edit/<no:int>", method="GET")
def edit_item(no):
    user = get_current_user()

    if user is None or user[2] != "admin":
        return abort(404, "Sorry, this page doesn't exist")

    if request.method == "POST":
        new_task = request.forms.get("task", "").strip()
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
            "UPDATE todo SET task = ?, status = ?, completed_at = ? WHERE id = ?",
            (new_task, new_status, completed_at, no),
        )
        connection.commit()
        connection.close()

        if cursor.rowcount == 0:
            return "Task not found"

        return redirect("/todo/")

    connection = sqlite3.connect("todo.db")
    row = connection.execute(
        "SELECT task, status FROM todo WHERE id = ?",
        (no,),
    ).fetchone()
    connection.close()

    if row is None:
        return "Task not found"

    return template(
        "./templates/edit.html",
        no=no,
        task=row[0],
        status=row[1],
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
