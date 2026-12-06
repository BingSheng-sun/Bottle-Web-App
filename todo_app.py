import sqlite3
from bottle import Bottle, redirect, request, response, static_file, template
from datetime import datetime, timezone


todo_app = Bottle()


@todo_app.route('/')
def todo_list():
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
            )

@todo_app.route("/admin/new", method='POST')
@todo_app.route("/admin/new", method='GET')
def new_item():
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


@todo_app.route("/admin/edit/<no:int>", method="POST")
@todo_app.route("/admin/edit/<no:int>", method="GET")
def edit_item(no):
    if request.method == "POST":
        new_task = request.forms.get("task", "").strip()
        if not new_task:
            return "Task shouldn't be empty"

        new_status = request.forms.get("status", "")
        if new_status == "open":
            new_status = 1
        elif new_status == "closed":
            new_status = 0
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


@todo_app.route('/static/<filepath:path>')
def serve_static(filepath):
    return static_file(
        filepath,
        root='/home/admin/codex-domain/PYTHON/Bottle_Project/static',
    )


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

@todo_app.route("/admin/delete/<no:int>", method="POST")
def delete_todo(no):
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


@todo_app.error(404)
def error404(error):
    return "Sorry, this page does not exist"
