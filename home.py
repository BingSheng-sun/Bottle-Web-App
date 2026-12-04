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

if __name__ == '__main__':
    app.run(host='localhost', port=8080, debug=True, reloader=True)
