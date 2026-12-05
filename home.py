from bottle import route, run, Bottle, template, request
import sqlite3

app = Bottle()

@app.route('/')
@app.route('/hello')
def index():
    return template('./templates/index.html')

@app.route('/todo')
def todo_list():
    connection = sqlite3.connect("todo.db")

    rows = connection.execute(
            "SELECT id, task FROM todo WHERE status = 1 ORDER BY id"
            ).fetchall()

    connection.close()

    return template('./templates/todo.html', rows=rows)

@app.route("/new", method='POST')
@app.route("/new", method='GET')
def new_item():
    if request.method == "POST":
        new_task = request.forms.get('task', '').strip()

        if not new_task:
            return "Task cannot be empty"

        connection = sqlite3.connect("todo.db")
        cursor = connection.execute(
                "INSERT INTO todo (task, status) VALUES (?, ?)",
                (new_task, 1),
        )
        new_id = cursor.lastrowid
        connection.commit()
        connection.close()

        return f"New task inserted. ID = {new_id}"
    return template('./templates/new.html')

@app.route("/edit/<no:int>", method="POST")
@app.route("/edit/<no:int>", method="GET")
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
                (new_task, new_status, no)
                )
        connection.commit()
        connection.close()

        if cursor.rowcount == 0:
            
            return "Task not found"

        return "Task has be changed"

    if request.method == "GET":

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

if __name__ == '__main__':
    app.run(host='localhost', port=8080, debug=True, reloader=True)
