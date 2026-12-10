"""Integration tests for ToDo requests using temporary databases."""
import io
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from unittest.mock import patch
from wsgiref.util import setup_testing_defaults

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("TODO_COOKIE_SECRET", "isolated-test-key")

from auth_utils import hash_password
from home import app
from tools.beijing_time import get_period_start


def request(path, method="GET", data=None, cookie=None):
    body = urlencode(data or {}).encode()
    environ = {}
    setup_testing_defaults(environ)
    environ.update({
        "PATH_INFO": path,
        "REQUEST_METHOD": method,
        "CONTENT_TYPE": "application/x-www-form-urlencoded",
        "CONTENT_LENGTH": str(len(body)),
        "wsgi.input": io.BytesIO(body),
    })
    if cookie:
        environ["HTTP_COOKIE"] = cookie
    response = {}

    def start_response(status, headers, exc_info=None):
        response["status"] = status
        response["headers"] = headers

    result = app(environ, start_response)
    try:
        response["body"] = b"".join(result).decode("utf-8")
    finally:
        if hasattr(result, "close"):
            result.close()
    return response


class TodoWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.previous_cwd = Path.cwd()
        cls.temp = tempfile.TemporaryDirectory(prefix=".todo-tests-", dir=ROOT)
        cls.directory = Path(cls.temp.name)
        shutil.copytree(ROOT / "templates", cls.directory / "templates")
        for script in ("init-todo-db.py", "init-users-db.py"):
            subprocess.run([sys.executable, str(ROOT / "tools" / script)], cwd=cls.directory, check=True, capture_output=True)
        os.chdir(cls.directory)
        password_hash = hash_password("test-password")
        with sqlite3.connect("users.db") as connection:
            connection.executemany(
                "INSERT INTO users (id, username, password_hash, role, created_at) VALUES (?, ?, ?, ?, ?)",
                [(1, "customer1", password_hash, "customer", "2026-01-01"),
                 (2, "customer2", password_hash, "customer", "2026-01-01"),
                 (3, "admin", password_hash, "admin", "2026-01-01")],
            )
        cls.cookies = {}
        for name in ("customer1", "customer2", "admin"):
            result = request("/user/login", "POST", {"username": name, "password": "test-password"})
            assert result["status"].startswith("302") or result["status"].startswith("303"), result
            cls.cookies[name] = next(value.split(";", 1)[0] for key, value in result["headers"] if key.lower() == "set-cookie")

    @classmethod
    def tearDownClass(cls):
        os.chdir(cls.previous_cwd)
        cls.temp.cleanup()

    def setUp(self):
        with sqlite3.connect("todo.db") as connection:
            connection.execute("DELETE FROM suggestions")
            connection.execute("DELETE FROM todo")

    def test_refresh_boundary(self):
        before = datetime(2026, 12, 8, 1, 59, tzinfo=timezone.utc)
        after = datetime(2026, 12, 8, 2, 0, tzinfo=timezone.utc)
        self.assertEqual(get_period_start(before).isoformat(), "2026-12-07T10:00:00+08:00")
        self.assertEqual(get_period_start(after).isoformat(), "2026-12-08T10:00:00+08:00")

    def test_submission_across_refresh_boundary(self):
        class BeforeRefresh(datetime):
            @classmethod
            def now(cls, tz=None):
                return datetime(2026, 12, 8, 1, 59, 59, tzinfo=timezone.utc)

        class AfterRefresh(datetime):
            @classmethod
            def now(cls, tz=None):
                return datetime(2026, 12, 8, 2, 0, tzinfo=timezone.utc)

        with patch("todo_app.datetime", BeforeRefresh):
            first = request("/todo/suggestions", "POST", {"content": "before refresh"}, self.cookies["customer1"])
        with patch("todo_app.datetime", AfterRefresh):
            second = request("/todo/suggestions", "POST", {"content": "after refresh"}, self.cookies["customer1"])
        self.assertTrue(first["status"].startswith("303"))
        self.assertTrue(second["status"].startswith("303"))
        with sqlite3.connect("todo.db") as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM suggestions WHERE user_id=1").fetchone()[0], 2)

    def test_admin_routes_reject_other_users(self):
        for cookie in (None, self.cookies["customer1"]):
            for path, method in (("/todo/admin/edit/1", "GET"), ("/todo/admin/edit/1", "POST"), ("/todo/admin/delete/1", "POST")):
                with self.subTest(cookie=bool(cookie), path=path, method=method):
                    self.assertTrue(request(path, method, cookie=cookie)["status"].startswith("404"))

    def test_suggestion_limit_and_history_duplicates(self):
        first = request("/todo/suggestions", "POST", {"content": "first idea"}, self.cookies["customer1"])
        self.assertTrue(first["status"].startswith("303"))
        duplicate = request("/todo/suggestions", "POST", {"content": "first idea"}, self.cookies["customer2"])
        self.assertIn("already exists", duplicate["body"])
        limited = request("/todo/suggestions", "POST", {"content": "other idea"}, self.cookies["customer1"])
        self.assertIn("one suggestion", limited["body"])
        with sqlite3.connect("todo.db") as connection:
            connection.execute("UPDATE suggestions SET status = 'rejected'")
        historical = request("/todo/suggestions", "POST", {"content": "first idea"}, self.cookies["customer2"])
        self.assertIn("already exists", historical["body"])

    def test_suggestion_length_boundary(self):
        too_long = request("/todo/suggestions", "POST", {"content": "a" * 501}, self.cookies["customer1"])
        with sqlite3.connect("todo.db") as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM suggestions").fetchone()[0], 0)
        self.assertFalse(too_long["status"].startswith("303"))
        allowed = request("/todo/suggestions", "POST", {"content": "a" * 500}, self.cookies["customer1"])
        self.assertTrue(allowed["status"].startswith("303"))

    def test_suggestion_form_exposes_length_limit(self):
        page = request("/todo/new", cookie=self.cookies["customer1"])["body"]
        self.assertIn('maxlength="500"', page)

    def test_completed_table_visible_to_admin_only(self):
        public = request("/todo/")["body"]
        customer = request("/todo/", cookie=self.cookies["customer1"])["body"]
        admin = request("/todo/", cookie=self.cookies["admin"])["body"]
        self.assertNotIn("Completed Tasks</h1>", public)
        self.assertNotIn("Completed Tasks</h1>", customer)
        self.assertIn("Completed Tasks</h1>", admin)
        self.assertIn("Recently Completed", public)
        self.assertIn("Historical Articles", public)

    def test_suggestion_success_page_has_navigation(self):
        page = request("/todo/suggestions/thanks", cookie=self.cookies["customer1"])["body"]
        self.assertRegex(page, r'href="/todo/?"')
        self.assertIn('href="/user/me"', page)

    def test_admin_create_edit_and_soft_delete(self):
        cookie = self.cookies["admin"]
        result = request("/todo/admin/new", "POST", {"task": "test task"}, cookie)
        self.assertTrue(result["status"].startswith("302") or result["status"].startswith("303"))
        with sqlite3.connect("todo.db") as connection:
            task_id = connection.execute("SELECT id FROM todo WHERE task = ?", ("test task",)).fetchone()[0]
        result = request(f"/todo/admin/edit/{task_id}", "POST", {"task": "edited task", "status": "closed", "article_url": "/"}, cookie)
        self.assertTrue(result["status"].startswith("302") or result["status"].startswith("303"))
        with sqlite3.connect("todo.db") as connection:
            task = connection.execute("SELECT task,status,completed_at,article_url FROM todo WHERE id=?", (task_id,)).fetchone()
            self.assertEqual((task[0], task[1], task[3]), ("edited task", 0, "/"))
            self.assertIsNotNone(task[2])
        result = request(f"/todo/admin/delete/{task_id}", "POST", cookie=cookie)
        self.assertTrue(result["status"].startswith("302") or result["status"].startswith("303"))
        with sqlite3.connect("todo.db") as connection:
            self.assertIsNotNone(connection.execute("SELECT deleted_at FROM todo WHERE id=?", (task_id,)).fetchone()[0])
        self.assertNotIn("edited task", request("/todo/")["body"])

    def test_public_page_and_admin_controls(self):
        with sqlite3.connect("todo.db") as connection:
            connection.execute("INSERT INTO todo (task,status,created_at) VALUES ('visible task',1,'2026-01-01')")
        public = request("/todo/")["body"]
        admin = request("/todo/", cookie=self.cookies["admin"])["body"]
        self.assertIn("visible task", public)
        self.assertNotIn("/todo/admin/edit/", public)
        self.assertIn("/todo/admin/edit/", admin)

    def test_pages_show_beijing_time_and_handle_missing_time(self):
        with sqlite3.connect("todo.db") as connection:
            connection.execute("INSERT INTO todo (task,status,created_at) VALUES ('timed task',1,'2026-12-08T02:00:00+00:00')")
            connection.execute("INSERT INTO todo (task,status,created_at) VALUES ('old task',1,NULL)")
            connection.execute("INSERT INTO suggestions (user_id,content,created_at) VALUES (1,'timed suggestion','2026-12-08T02:00:00+00:00')")
        for path, cookie in (("/todo/", None), ("/user/me", self.cookies["customer1"]), ("/todo/suggestions/thanks", self.cookies["admin"])):
            with self.subTest(path=path):
                response = request(path, cookie=cookie)
                self.assertTrue(response["status"].startswith("200"))
                self.assertIn("2026-12-08 10:00", response["body"])
                self.assertNotIn("2026-12-08T02:00:00+00:00", response["body"])

    def test_accept_suggestion_once_and_show_only_owner_feedback(self):
        with sqlite3.connect("todo.db") as connection:
            connection.execute("INSERT INTO suggestions (id,user_id,content,created_at) VALUES (1,1,'my idea','2026-01-01')")
        form = {"content": "my article", "status": "accepted", "feedback": "thank you"}
        first = request("/todo/suggestions/handle/1", "POST", form, self.cookies["admin"])
        self.assertTrue(first["status"].startswith("303") or first["status"].startswith("302"))
        repeat = request("/todo/suggestions/handle/1", "POST", form, self.cookies["admin"])
        self.assertIn("already been handled", repeat["body"])
        with sqlite3.connect("todo.db") as connection:
            self.assertEqual(connection.execute("SELECT status,feedback FROM suggestions WHERE id=1").fetchone(), ("accepted", "thank you"))
            self.assertEqual(connection.execute("SELECT count(*) FROM todo WHERE task='my article' AND created_at IS NOT NULL").fetchone()[0], 1)
        owner = request("/user/me", cookie=self.cookies["customer1"])
        other = request("/user/me", cookie=self.cookies["customer2"])
        self.assertIn("thank you", owner["body"])
        self.assertNotIn("thank you", other["body"])

    def test_failed_task_creation_does_not_accept_suggestion(self):
        with sqlite3.connect("todo.db") as connection:
            connection.execute("INSERT INTO suggestions (id,user_id,content,created_at) VALUES (1,1,'failure case','2026-01-01')")
        captured_connections = []

        def fail_insert(connection, task):
            captured_connections.append(connection)
            raise RuntimeError("simulated failure")

        with patch("todo_app.insert_task", side_effect=fail_insert):
            response = request("/todo/suggestions/handle/1", "POST", {"content": "failure case", "status": "accepted", "feedback": ""}, self.cookies["admin"])
        try:
            self.assertTrue(response["status"].startswith("500"))
            with sqlite3.connect("todo.db", timeout=0.1) as other:
                other.execute("BEGIN IMMEDIATE")
                other.rollback()
        finally:
            for connection in captured_connections:
                try:
                    connection.rollback()
                    connection.close()
                except sqlite3.ProgrammingError:
                    pass
        with sqlite3.connect("todo.db") as connection:
            self.assertEqual(connection.execute("SELECT status FROM suggestions WHERE id=1").fetchone()[0], "pending")
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM todo").fetchone()[0], 0)

    def test_simultaneous_submissions_allow_only_one(self):
        barrier = threading.Barrier(2)

        def submit(content):
            barrier.wait(timeout=5)
            return request("/todo/suggestions", "POST", {"content": content}, self.cookies["customer1"])

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(submit, ("concurrent idea A", "concurrent idea B")))
        self.assertEqual(sum(result["status"].startswith("303") for result in results), 1)
        self.assertTrue(any("one suggestion" in result["body"] for result in results))
        with sqlite3.connect("todo.db") as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM suggestions WHERE user_id=1").fetchone()[0], 1)


if __name__ == "__main__":
    unittest.main()
