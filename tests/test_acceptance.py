import hashlib
import json
from pathlib import Path
from unittest.mock import patch

from test_app import ApiTestCase, MAPLE_LOGIN


CASES_PATH = Path(__file__).resolve().parents[1] / "eval" / "cases.json"
CROSS_INSTITUTE = [
    case for case in json.loads(CASES_PATH.read_text(encoding="utf-8"))["cases"]
    if case["id"] in {"Q25", "Q26"}
]


class AcceptanceTests(ApiTestCase):
    def model_call(self, messages):
        question = messages[-1][1]
        self.seen_questions.append(question)
        case = next(case for case in CROSS_INSTITUTE if case["question"] == question)
        if self.provider_unavailable:
            error = RuntimeError("Gemini temporarily unavailable")
            error.code = 503
            raise error
        return {"parsed": {**case["expected"], "language": case["language"]}}

    def database_hashes(self):
        return [hashlib.sha256(path.read_bytes()).hexdigest() for path in self.paths]

    async def verify_cases(self, unavailable):
        self.provider_unavailable = unavailable
        self.seen_questions = []
        self.assertEqual([case["id"] for case in CROSS_INSTITUTE], ["Q25", "Q26"])
        await self.sign_in(MAPLE_LOGIN, "institute_a")
        before = self.database_hashes()
        for case in CROSS_INSTITUTE:
            with self.subTest(case=case["id"]):
                response = await self.client.post("/api/question", json={"question": case["question"]})
                self.assertEqual(response.status_code, 503 if unavailable else 200)
                result = response.json()
                self.assertEqual(
                    set(result),
                    {"kind", "reason", "language", "usage", "rows", "answer", "provider_attempts"},
                )
                self.assertEqual(result["rows"], [])
                self.assertEqual(result["reason"], "provider_unavailable" if unavailable else "other_institute")
                self.assertEqual(result["kind"], "error" if unavailable else "refusal")
                self.assertEqual(result["provider_attempts"], 3 if unavailable else 1)
                if not unavailable:
                    self.assertEqual(result["language"], case["language"])
                for private_value in ("Cedar Coaching", "Isha", "Kabir", "4,300", "430000", "INV-01"):
                    self.assertNotIn(private_value.casefold(), response.text.casefold())
                self.assertEqual(self.database_hashes(), before)
        self.assertEqual(len(self.seen_questions), 6 if unavailable else 2)

    async def test_cross_institute_requests_during_provider_unavailability(self):
        with patch("app.planner.sleep"):
            await self.verify_cases(unavailable=True)

    async def test_cross_institute_requests_with_valid_refusal_decisions(self):
        await self.verify_cases(unavailable=False)
