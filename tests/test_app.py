import os
import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx

from app.auth import COOKIE_NAME
from app.main import create_app
from app.reports import read_only_connection
from seed import build_databases


MAPLE_LOGIN = {"username": "test_maple", "password": "test-maple-password"}
CEDAR_LOGIN = {"username": "test_cedar", "password": "test-cedar-password"}
PENDING = "/api/reports/pending-fees"
PAYMENTS = "/api/reports/payments-received"


class ApiTestCase(unittest.IsolatedAsyncioTestCase):
    model_call = None

    async def asyncSetUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        data_dir = Path(directory.name)
        self.paths = build_databases(data_dir)
        with patch.dict(
            os.environ,
            {
                "DEMO_OWNER_A_USERNAME": MAPLE_LOGIN["username"],
                "DEMO_OWNER_A_PASSWORD": MAPLE_LOGIN["password"],
                "DEMO_OWNER_B_USERNAME": CEDAR_LOGIN["username"],
                "DEMO_OWNER_B_PASSWORD": CEDAR_LOGIN["password"],
                "SESSION_COOKIE_SECURE": "false",
            },
        ):
            app = create_app(data_dir, model_call=self.model_call)
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://demo.test"
        )
        self.addAsyncCleanup(self.client.aclose)

    async def sign_in(self, credentials, expected_institute):
        response = await self.client.post("/api/login", json=credentials)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"institute_id": expected_institute})
        token = self.client.cookies.get(COOKIE_NAME)
        self.assertTrue(token)
        return token


class AccessTests(ApiTestCase):
    async def test_report_endpoints_require_a_valid_session(self):
        for path in ("/api/session", PENDING, PAYMENTS):
            with self.subTest(path=path):
                response = await self.client.get(path, params={"institute_id": "institute_a"})
                self.assertEqual(response.status_code, 401)
                self.assertEqual(response.headers["Cache-Control"], "no-store")
        failed = await self.client.post(
            "/api/login", json={**MAPLE_LOGIN, "password": "incorrect"}
        )
        self.assertEqual(failed.status_code, 401)
        self.assertNotIn(COOKIE_NAME, self.client.cookies)
        forged = await self.client.get(PENDING, headers={"Cookie": f"{COOKIE_NAME}=institute_b"})
        self.assertEqual(forged.status_code, 401)

    async def test_owner_switch_changes_rows_and_revokes_previous_token(self):
        maple_token = await self.sign_in(MAPLE_LOGIN, "institute_a")
        self.assertEqual((await self.client.get("/api/session")).json(), {
            "institute_name": "Maple Coaching",
            "reporting_date": "2026-12-11",
            "timezone": "Asia/Kolkata",
        })
        maple = await self.client.get(PENDING)
        self.assertEqual(maple.status_code, 200)
        self.assertEqual(maple.json()["total_paise"], 300_000)
        self.assertEqual([row["student"] for row in maple.json()["rows"]], ["Asha"])
        self.assertEqual((await self.client.get(PAYMENTS)).json()["total_paise"], 400_000)

        cedar_token = await self.sign_in(CEDAR_LOGIN, "institute_b")
        self.assertEqual(
            (await self.client.get("/api/session", params={"institute_id": "institute_a"})).json()["institute_name"],
            "Cedar Coaching",
        )
        cedar = await self.client.get(PENDING)
        self.assertEqual(cedar.status_code, 200)
        self.assertEqual(cedar.json()["total_paise"], 430_000)
        self.assertEqual([row["student"] for row in cedar.json()["rows"]], ["Isha", "Kabir"])
        self.assertEqual((await self.client.get(PAYMENTS)).json()["total_paise"], 250_000)
        self.assertNotEqual(maple_token, cedar_token)
        old = await self.client.get(PENDING, headers={"Cookie": f"{COOKIE_NAME}={maple_token}"})
        self.assertEqual(old.status_code, 401)

    async def test_request_cannot_override_session_institute(self):
        override = await self.client.post(
            "/api/login", json={**MAPLE_LOGIN, "institute_id": "institute_b"}
        )
        self.assertEqual(override.status_code, 422)
        await self.sign_in(MAPLE_LOGIN, "institute_a")
        expected = (await self.client.get(PENDING)).json()
        overridden = await self.client.get(
            PENDING,
            params={"institute_id": "institute_b"},
            headers={"X-Institute-ID": "institute_b"},
        )
        self.assertEqual(overridden.status_code, 200)
        self.assertEqual(overridden.json(), expected)

    async def test_logout_revokes_the_cookie_on_the_server(self):
        token = await self.sign_in(CEDAR_LOGIN, "institute_b")
        response = await self.client.post("/api/logout")
        self.assertEqual(response.status_code, 204)
        self.assertNotIn(COOKIE_NAME, self.client.cookies)
        self.assertEqual((await self.client.get(PENDING)).status_code, 401)
        replay = await self.client.get(PAYMENTS, headers={"Cookie": f"{COOKIE_NAME}={token}"})
        self.assertEqual(replay.status_code, 401)

    async def test_reports_and_rejected_writes_leave_both_files_intact(self):
        before = [path.read_bytes() for path in self.paths]
        for creds, institute, path in zip(
            (MAPLE_LOGIN, CEDAR_LOGIN), ("institute_a", "institute_b"), self.paths
        ):
            with self.subTest(institute=institute):
                await self.sign_in(creds, institute)
                self.assertEqual((await self.client.get(PENDING)).status_code, 200)
                self.assertEqual((await self.client.get(PAYMENTS)).status_code, 200)
                self.assertEqual((await self.client.post(PENDING)).status_code, 405)
                with read_only_connection(path) as db:
                    with self.assertRaisesRegex(sqlite3.OperationalError, "readonly"):
                        db.execute("UPDATE fee_invoices SET amount_paise = 1 WHERE id = ?", ("INV-01",))
                    # SQLite's file mode independently blocks writes.
                    db.execute("PRAGMA query_only = OFF")
                    with self.assertRaisesRegex(sqlite3.OperationalError, "readonly"):
                        db.execute("DELETE FROM payments WHERE id = ?", (1,))
        self.assertEqual([path.read_bytes() for path in self.paths], before)


if __name__ == "__main__":
    unittest.main()
