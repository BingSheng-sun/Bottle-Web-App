from bottle import Bottle, run, template

from todo_app import todo_app
from users_app import users_app, get_current_user


app = Bottle()


@app.route('/')
@app.route('/index')
def index():
    user = get_current_user()
    return template('./templates/index.html', user=user)


app.mount('/todo', todo_app)
app.mount('/user', users_app)


if __name__ == '__main__':
    app.run(host='localhost', port=8080, debug=True, reloader=True)
