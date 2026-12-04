from bottle import route, run, Bottle, template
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

if __name__ == '__main__':
    app.run(host='localhost', port=8080, debug=True, reloader=True)
