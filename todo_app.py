import sqlite3

from bottle import Bottle, redirect, request, response, static_file, template


todo_app = Bottle()


@todo_app.route('/')
def todo_list():
    connection = sqlite3.connect("todo.db")
    rows = connection.execute(
        "SELECT id, task FROM todo WHERE status = 1 ORDER BY id"
    ).fetchall()
    connection.close()

    return template('./templates/todo.html', rows=rows)


@todo_app.route("/new", method='POST')
@todo_app.route("/new", method='GET')
def new_item():
    if request.method == "POST":
        new_task = request.forms.get('task', '').strip()

        if not new_task:
            return "Task cannot be empty"

        connection = sqlite3.connect("todo.db")
        connection.execute(
            "INSERT INTO todo (task, status) VALUES (?, ?)",
            (new_task, 1),
        )
        connection.commit()
        connection.close()

        return redirect("/todo/")

    return template('./templates/new.html')


@todo_app.route("/edit/<no:int>", method="POST")
@todo_app.route("/edit/<no:int>", method="GET")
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
        cursor = connection.execute(
            "UPDATE todo SET task = ?, status = ? WHERE id = ?",
            (new_task, new_status, no),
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
        "SELECT id, task, status FROM todo WHERE id = ?",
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


@todo_app.error(404)
def error404(error):
    return "Sorry, this page does not exist"
