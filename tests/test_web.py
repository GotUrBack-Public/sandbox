"""Tests for the web interface. Skipped if its dependencies are not installed.

Install them with: python -m pip install -r requirements-dev.txt
"""

import json
import unittest

try:
    from fastapi.testclient import TestClient
except ImportError:  # pragma: no cover - depends on the environment
    TestClient = None

from datalib import DataStore

if TestClient is not None:
    from datalib.web.app import create_app, parse_import, records_to_csv
    from datalib.web.auth import AccessControl, format_code, normalize_code

HEADERS = {"X-Datalib-Request": "1"}
CODE = "ABCD2345"


@unittest.skipIf(TestClient is None, "web dependencies are not installed")
class WebTestCase(unittest.TestCase):
    def setUp(self):
        self.store = DataStore()
        self.access = AccessControl(CODE)
        self.app = create_app(self.store, self.access)
        self.client = TestClient(self.app, client=("192.168.1.20", 50000))

    def tearDown(self):
        self.client.close()
        self.store.close()

    def login(self, client=None, name="Ana"):
        client = client or self.client
        response = client.post("/api/login", json={"name": name, "code": "abcd-2345"},
                               headers=HEADERS)
        self.assertEqual(response.status_code, 200, response.text)
        return response


class AuthTests(WebTestCase):
    def test_api_requires_login(self):
        self.assertEqual(self.client.get("/api/collections").status_code, 401)
        self.assertEqual(self.client.get("/api/docs").status_code, 401)
        self.assertEqual(self.client.get("/api/health").status_code, 200)

    def test_mutations_require_request_header(self):
        response = self.client.post("/api/login", json={"name": "Ana", "code": CODE})
        self.assertEqual(response.status_code, 403)

    def test_wrong_code_and_lockout(self):
        for _ in range(4):
            response = self.client.post("/api/login", json={"name": "X", "code": "WRONG999"},
                                        headers=HEADERS)
            self.assertEqual(response.json()["error"], "wrong_code")
        self.client.post("/api/login", json={"name": "X", "code": "WRONG999"}, headers=HEADERS)
        locked = self.client.post("/api/login", json={"name": "X", "code": CODE}, headers=HEADERS)
        self.assertEqual(locked.status_code, 429)
        self.assertIn("Retry-After", locked.headers)
        with TestClient(self.app, client=("192.168.1.99", 1)) as other:
            self.login(other, name="Ben")

    def test_login_sets_secure_cookie_and_logout_ends_session(self):
        response = self.login()
        cookie = response.headers["set-cookie"].lower()
        self.assertIn("httponly", cookie)
        self.assertIn("samesite=strict", cookie)
        me = self.client.get("/api/me").json()
        self.assertEqual(me["name"], "Ana")
        self.assertEqual(me["online"], ["Ana"])
        self.client.post("/api/logout", headers=HEADERS)
        self.assertEqual(self.client.get("/api/me").status_code, 401)

    def test_blank_name_rejected(self):
        response = self.client.post("/api/login", json={"name": "   ", "code": CODE},
                                    headers=HEADERS)
        self.assertEqual(response.status_code, 422)

    def test_host_token_only_from_loopback_and_only_once(self):
        token = self.access.create_host_token()
        response = self.client.get(f"/auth/host/{token}", follow_redirects=False)
        self.assertEqual(response.status_code, 303)
        self.assertNotIn("set-cookie", response.headers)
        token = self.access.create_host_token()
        with TestClient(self.app, client=("127.0.0.1", 1)) as local:
            response = local.get(f"/auth/host/{token}", follow_redirects=False)
            self.assertIn("set-cookie", response.headers)
            self.assertEqual(local.get("/api/me").status_code, 200)
            again = local.get(f"/auth/host/{token}", follow_redirects=False)
            self.assertNotIn("set-cookie", again.headers)

    def test_security_headers(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("default-src 'self'", response.headers["content-security-policy"])
        self.assertEqual(response.headers["x-frame-options"], "DENY")


class RecordApiTests(WebTestCase):
    def setUp(self):
        super().setUp()
        self.login()

    def post(self, path, body):
        return self.client.post(path, json=body, headers=HEADERS)

    def test_crud_cycle(self):
        created = self.post("/api/record", {"collection": "customers", "id": "K1",
                                            "data": {"name": "Müller"}})
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.json()["updated_by"], "Ana")
        self.assertEqual(self.post("/api/record", {"collection": "customers", "id": "K1",
                                                   "data": {}}).json()["error"], "duplicate")
        updated = self.client.put("/api/record", headers=HEADERS, json={
            "collection": "customers", "id": "K1", "data": {"name": "Müller AG"}, "version": 1})
        self.assertEqual(updated.json()["version"], 2)
        stale = self.client.put("/api/record", headers=HEADERS, json={
            "collection": "customers", "id": "K1", "data": {"name": "x"}, "version": 1})
        self.assertEqual(stale.status_code, 409)
        self.assertEqual(stale.json()["current"]["data"], {"name": "Müller AG"})
        listing = self.client.get("/api/records", params={"collection": "customers"}).json()
        self.assertEqual(listing["total"], 1)
        self.assertEqual(self.client.get("/api/collections").json()[0]["count"], 1)
        deleted = self.client.delete("/api/record", params={"collection": "customers", "id": "K1"},
                                     headers=HEADERS)
        self.assertEqual(deleted.status_code, 200)
        missing = self.client.get("/api/record", params={"collection": "customers", "id": "K1"})
        self.assertEqual(missing.status_code, 404)
        actions = [e["action"] for e in self.client.get("/api/activity").json()]
        self.assertEqual(actions[:4], ["delete", "update", "create", "login"])

    def test_names_with_special_characters(self):
        collection, record_id = "a/b?c&d", "x/../y #1"
        self.assertEqual(self.post("/api/record", {"collection": collection, "id": record_id,
                                                   "data": {"ok": True}}).status_code, 201)
        found = self.client.get("/api/record", params={"collection": collection, "id": record_id})
        self.assertEqual(found.json()["data"], {"ok": True})

    def test_invalid_data(self):
        response = self.post("/api/record", {"collection": "c", "id": "1", "data": [1]})
        self.assertEqual(response.status_code, 422)
        response = self.post("/api/record", {"collection": " ", "id": "1", "data": {}})
        self.assertEqual(response.status_code, 422)

    def test_export_and_import_round_trip(self):
        self.post("/api/record", {"collection": "c", "id": "1",
                                  "data": {"name": "=SUM(A1)", "n": 5, "tags": ["a"], "x": None}})
        csv_text = self.client.get("/api/export", params={"collection": "c", "format": "csv"}).text
        self.assertIn("'=SUM(A1)", csv_text)
        json_text = self.client.get("/api/export", params={"collection": "c", "format": "json"}).text
        for fmt, content in (("csv", csv_text), ("json", json_text)):
            result = self.post("/api/import", {"collection": f"copy-{fmt}", "format": fmt,
                                               "content": content, "mode": "fail"})
            self.assertEqual(result.json(), {"created": 1, "updated": 0, "skipped": 0})
            copy = self.client.get("/api/record", params={"collection": f"copy-{fmt}", "id": "1"})
            self.assertEqual(copy.json()["data"],
                             {"name": "=SUM(A1)", "n": 5, "tags": ["a"], "x": None})

    def test_import_errors(self):
        bad = self.post("/api/import", {"collection": "c", "format": "json", "content": "{nope"})
        self.assertEqual(bad.status_code, 422)
        empty = self.post("/api/import", {"collection": "c", "format": "csv", "content": "id\n"})
        self.assertEqual(empty.status_code, 422)
        no_id = self.post("/api/import", {"collection": "c", "format": "csv",
                                          "content": "name\nAda\n"})
        self.assertEqual(no_id.status_code, 422)


@unittest.skipIf(TestClient is None, "web dependencies are not installed")
class HelperTests(unittest.TestCase):
    def test_code_formatting(self):
        self.assertEqual(normalize_code(" ab-cd 23 45 "), "ABCD2345")
        self.assertEqual(format_code("ABCD2345"), "ABCD-2345")
        generated = AccessControl().code
        self.assertEqual(len(generated), 8)
        self.assertNotRegex(generated, "[01ILO]")

    def test_short_fixed_code_rejected(self):
        with self.assertRaises(ValueError):
            AccessControl("abc")

    def test_session_expiry(self):
        now = [1000.0]
        access = AccessControl(CODE, session_idle_seconds=60, clock=lambda: now[0])
        session = access.create_session("Ana", "1.2.3.4")
        now[0] += 30
        self.assertIsNotNone(access.get_session(session.token))
        now[0] += 61
        self.assertIsNone(access.get_session(session.token))

    def test_lockout_expires(self):
        now = [0.0]
        access = AccessControl(CODE, max_failures=2, lockout_seconds=100, clock=lambda: now[0])
        access.check_code("x", "ip")
        access.check_code("x", "ip")
        from datalib.web.auth import TooManyAttempts
        with self.assertRaises(TooManyAttempts):
            access.check_code(CODE, "ip")
        now[0] += 101
        self.assertTrue(access.check_code(CODE, "ip"))

    def test_csv_parsing(self):
        pairs = parse_import("csv", "\ufeffid,a,b\n1,text,42\n2,,true\n\n")
        self.assertEqual(pairs, [("1", {"a": "text", "b": 42}), ("2", {"b": True})])
        text = records_to_csv([{"id": "1", "data": {"a": "x"}}, {"id": "2", "data": {"b": 1}}])
        self.assertEqual(text.splitlines(), ["id,a,b", "1,x,", "2,,1"])

    def test_json_object_import_form(self):
        self.assertEqual(parse_import("json", json.dumps({"1": {"a": 1}})), [("1", {"a": 1})])


if __name__ == "__main__":
    unittest.main()
