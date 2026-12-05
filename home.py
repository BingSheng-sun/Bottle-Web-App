from bottle import Bottle, run, template

from todo_app import todo_app


app = Bottle()


@app.route('/')
@app.route('/index')
def index():
    return template('./templates/index.html')


app.mount('/todo', todo_app)


if __name__ == '__main__':
    app.run(host='localhost', port=8080, debug=True, reloader=True)
