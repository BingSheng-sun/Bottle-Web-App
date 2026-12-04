from bottle import route, run, Bottle, template

app = Bottle()

@app.route('/')
@app.route('/hello')
def index():
    return template('./templates/index.html')

@app.route('/todo')
def todo_list():
    tasks = [
            "Bottle 最小开发",
            "理解 HTML 渲染应用",
            "To do list",
            ]
    return template('./templates/todo.html', tasks=tasks)

if __name__ == '__main__':
    app.run(host='localhost', port=8080, debug=True, reloader=True)
