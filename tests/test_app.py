import unittest
from app.server import route

class RouteTests(unittest.TestCase):
    def test_health(self):
        self.assertEqual(route("/health")[0], 200)

    def test_version(self):
        self.assertIn("version", route("/version")[1])

    def test_unknown(self):
        self.assertEqual(route("/nope")[0], 404)
