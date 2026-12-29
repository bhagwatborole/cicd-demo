import unittest
from app.server import route

class RouteTests(unittest.TestCase):
    def test_health(self):
        self.assertEqual(route("/health")[0], 200)

    def test_version(self):
        self.assertIn(b"version", route("/version")[2])

    def test_unknown(self):
        self.assertEqual(route("/nope")[0], 404)

    def test_home_is_html(self):
        status, kind, _ = route("/")
        self.assertEqual(status, 200)
        self.assertEqual(kind, "html")
