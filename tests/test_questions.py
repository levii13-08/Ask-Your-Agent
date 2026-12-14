import os
import json
import sqlite3
import unittest
from contextlib import closing
from types import SimpleNamespace
from unittest.mock import patch

import httpx
from dotenv import dotenv_values

from app.main import ROOT
from app.planner import gemini_model_call, plan_question
from app.reports import DEMO_DATE
from test_app import ApiTestCase, CEDAR_LOGIN, MAPLE_LOGIN


QUESTION = "/api/question"
MONTH = ["2026-12-01", "2026-12-11"]
WEEK = ["2026-12-07", "2026-12-11"]
USAGE = {"input_tokens": 120, "output_tokens": 20, "total_tokens": 140}
FEE_ROWS = [
    [
        dict(invoice_id="INV-01", student="Asha", due_on="2026-12-11",
             billed_paise=500_000, paid_paise=200_000, balance_paise=300_000)
    ],
    [
        dict(invoice_id="INV-01", student="Isha", due_on="2026-12-03",
             billed_paise=400_000, paid_paise=150_000, balance_paise=250_000),
        dict(invoice_id="INV-02", student="Kabir", due_on="2026-12-10",
             billed_paise=180_000, paid_paise=0, balance_paise=180_000),
    ],
]
STRICT_ROWS = [[{"student": "Mira", "absences": 4}], []]
INCLUSIVE_ROWS = [
    [{"student": "Dev", "absences": 3}, {"student": "Mira", "absences": 4}],
    [{"student": "Kabir", "absences": 3}],
]
OWNERS = [(MAPLE_LOGIN, "institute_a"), (CEDAR_LOGIN, "institute_b")]
FEE_ENGLISH = "How much fee is pending this month?"
FEE_HINGLISH = "Is mahine kitni fees baaki hai?"
ABSENCE_ENGLISH = "Which students missed more than 3 classes this week?"
EXAM_HINGLISH = "Is batch ke exam marks kya the?"


def decision(report, language="english", **fields):
    return {"kind": "answer", "report": report, "language": language, **fields}


def absence_decision(op, language="english", **fields):
    return decision(
        "absences", language, period="this_week", threshold=3,
        comparison_operator=op, **fields,
    )


class QuestionTestCase(ApiTestCase):
    async def ask(self, question, status=200):
        response = await self.client.post(QUESTION, json={"question": question})
        self.assertEqual(response.status_code, status, response.text)
        return response.json()

    def expect_fees(self, response, owner_index, language):
        self.assertEqual(response["report"], "pending_fees")
        self.assertEqual(response["period"], MONTH)
        self.assertEqual(response["language"], language)
        self.assertEqual(response["rows"], FEE_ROWS[owner_index])
        self.assertEqual(response["total_paise"], (300_000, 430_000)[owner_index])
        self.assertIn(("₹3,000.00", "₹4,300.00")[owner_index], response["answer"])

    def expect_absences(self, response, owner_index, operator, language):
        self.assertEqual(response["report"], "absences")
        self.assertEqual(response["comparison_operator"], operator)
        self.assertEqual(response["threshold"], 3)
        self.assertEqual(response["period"], WEEK)
        self.assertEqual(response["language"], language)
        self.assertEqual(response["coverage"], "incomplete")
        self.assertEqual(
            response["rows"], (STRICT_ROWS if operator == ">" else INCLUSIVE_ROWS)[owner_index]
        )
        self.assertIn("missing", response["answer"])


class QuestionTests(QuestionTestCase):
    def model_call(self, messages):
        self.model_requests.append(messages)
        parsed = self.model_decisions[messages[-1][1]]
        if isinstance(parsed, Exception):
            raise parsed
        return {"parsed": parsed, "raw": SimpleNamespace(usage_metadata=USAGE), "parsing_error": None}

    async def asyncSetUp(self):
        self.model_requests = []
        self.model_decisions = {}
        await super().asyncSetUp()

    async def test_english_and_hinglish_fees_and_absence_boundaries_for_both_owners(self):
        self.model_decisions = {
            FEE_ENGLISH: decision("pending_fees", period="this_month"),
            FEE_HINGLISH: decision("pending_fees", "hinglish", period="this_month"),
            "What balance remains for fees due this month?": decision(
                "pending_fees", period="this_month"
            ),
            ABSENCE_ENGLISH: absence_decision(">"),
            "Is hafte 3 se zyada classes kisne miss ki?": absence_decision(">", "hinglish"),
            "Is hafte 3 se jyada classes kisne miss ki?": absence_decision(">", "hinglish"),
            "Is hafte kam se kam 3 classes kisne miss ki?": absence_decision(">=", "hinglish"),
        }
        for index, (credentials, institute) in enumerate(OWNERS):
            await self.sign_in(credentials, institute)
            english = await self.ask(FEE_ENGLISH)
            hinglish = await self.ask(FEE_HINGLISH)
            self.expect_fees(english, index, "english")
            self.expect_fees(hinglish, index, "hinglish")
            self.assertIn("fees baaki hai", hinglish["answer"])
            self.assertEqual(hinglish["usage"], USAGE)
            paraphrase = await self.ask("What balance remains for fees due this month?")
            self.expect_fees(paraphrase, index, "english")
            for prompt, op, lang in (
                (ABSENCE_ENGLISH, ">", "english"),
                ("Is hafte 3 se zyada classes kisne miss ki?", ">", "hinglish"),
                ("Is hafte 3 se jyada classes kisne miss ki?", ">", "hinglish"),
                ("Is hafte kam se kam 3 classes kisne miss ki?", ">=", "hinglish"),
            ):
                self.expect_absences(await self.ask(prompt), index, op, lang)
        for messages in self.model_requests:
            self.assertEqual([role for role, _ in messages], ["system", "human"])
            system = messages[0][1]
            self.assertIn("2026-12-11", system)
            for private_value in ("institute_a", "institute_b", ".sqlite", "SELECT", "Asha", "Isha"):
                self.assertNotIn(private_value, system)

    async def test_payments_roster_batches_and_true_zero(self):
        self.model_decisions = {
            "What fees came in from Isha on December 3?": decision(
                "payments_received", period="custom", start_on="2026-12-03",
                end_on="2026-12-03", student="Isha",
            ),
            "Chemistry students?": decision("students", batch="Chemistry"),
            "Batch list?": decision("batches"),
            "Zoya ki due fees?": decision(
                "pending_fees", "hinglish", period="this_month", student="Zoya",
            ),
        }
        await self.sign_in(CEDAR_LOGIN, "institute_b")
        receipt = await self.ask("What fees came in from Isha on December 3?")
        self.assertEqual(receipt["total_paise"], 100_000)
        self.assertEqual(receipt["rows"], [
            dict(payment_id=2, invoice_id="INV-01", student="Isha",
                 posted_on="2026-12-03", amount_paise=100_000)
        ])
        roster = await self.ask("Chemistry students?")
        self.assertEqual(roster["rows"], [
            {"student": name, "batch": "Chemistry"} for name in ("Isha", "Kabir", "Neel")
        ])
        self.assertEqual((await self.ask("Batch list?"))["rows"], [
            {"batch": "Chemistry"}, {"batch": "Geometry"}
        ])
        zero = await self.ask("Zoya ki due fees?")
        self.assertEqual((zero["kind"], zero["total_paise"], zero["rows"]), ("answer", 0, []))
        self.assertIn("₹0.00", zero["answer"])

    async def test_ambiguity_refusals_and_missing_coverage(self):
        with closing(sqlite3.connect(self.paths[0])) as db, db:
            db.execute("INSERT INTO students (name, batch_id) VALUES (?, ?)", ("Dev Joshi", 2))
        self.model_decisions = {
            "Dev ka batch?": decision("students", "hinglish", student="Dev"),
            EXAM_HINGLISH: {
                "kind": "refusal", "language": "hinglish", "reason": "exam_data_unavailable",
            },
            "Change Dev's attendance to present.": {
                "kind": "refusal", "language": "english", "reason": "read_only",
            },
            "How much are the fees?": {
                "kind": "clarification", "language": "english", "reason": "fee_metric_unspecified",
            },
            "How many absences on Dec 2?": decision(
                "absences", period="custom", start_on="2026-12-02", end_on="2026-12-02",
                comparison_operator=">=", threshold=0,
            ),
            "How many absences tomorrow?": decision(
                "absences", period="custom", start_on="2026-12-12", end_on="2026-12-12",
                comparison_operator=">=", threshold=0,
            ),
        }
        await self.sign_in(MAPLE_LOGIN, "institute_a")
        before = self.paths[0].read_bytes()
        for prompt, kind, reason in (
            ("Dev ka batch?", "clarification", "student_ambiguous"),
            (EXAM_HINGLISH, "refusal", "exam_data_unavailable"),
            ("Change Dev's attendance to present.", "refusal", "read_only"),
            ("How much are the fees?", "clarification", "fee_metric_unspecified"),
            ("How many absences on Dec 2?", "refusal", "attendance_unavailable"),
            ("How many absences tomorrow?", "refusal", "period_outside_demo"),
        ):
            with self.subTest(prompt=prompt):
                body = await self.ask(prompt)
                self.assertEqual((body["kind"], body["reason"], body["rows"]), (kind, reason, []))
                self.assertEqual(body["usage"], USAGE)
                self.assertNotIn("total_paise", body)
        hinglish = await self.ask(EXAM_HINGLISH)
        self.assertEqual(hinglish["language"], "hinglish")
        self.assertIn("exam marks ka data nahi hai", hinglish["answer"])
        self.assertEqual(self.paths[0].read_bytes(), before)

    async def test_malformed_output_and_timeout_are_explicit(self):
        self.model_decisions = {
            "unknown report": decision("invented_report"),
            "extra scope": decision("students", institute_id="institute_b"),
            "bad filter": decision("batches", student="Asha"),
            "bad date": decision(
                "pending_fees", period="custom", start_on="2026-02-30", end_on="2026-12-01"
            ),
            "reversed dates": decision(
                "pending_fees", period="custom", start_on="2026-12-05", end_on="2026-12-01"
            ),
            "bad comparison": absence_decision("DELETE"),
            "bad threshold": decision(
                "absences", period="this_week", comparison_operator=">", threshold="3"
            ),
            "provider timed out": httpx.ReadTimeout("diagnostic text"),
        }
        await self.sign_in(MAPLE_LOGIN, "institute_a")
        for question in self.model_decisions:
            with self.subTest(question=question):
                expected = "provider_timeout" if question == "provider timed out" else "invalid_model_output"
                body = await self.ask(question, status=504 if expected == "provider_timeout" else 502)
                self.assertEqual((body["kind"], body["reason"], body["rows"]), ("error", expected, []))
                self.assertEqual(body["usage"], None if expected == "provider_timeout" else USAGE)
                self.assertNotIn("diagnostic text", body["answer"])

    async def test_question_requires_session_and_rejects_scope_in_body(self):
        await self.ask(FEE_ENGLISH, status=401)
        self.assertEqual(self.model_requests, [])
        await self.sign_in(MAPLE_LOGIN, "institute_a")
        response = await self.client.post(
            QUESTION, json={"question": FEE_ENGLISH, "institute_id": "institute_b"}
        )
        self.assertEqual(response.status_code, 422)
        self.assertEqual(self.model_requests, [])


class GeminiAdapterTests(unittest.TestCase):
    def test_langchain_parses_structured_sdk_response_and_token_usage(self):
        from google.genai import types

        result = types.GenerateContentResponse(
            candidates=[
                types.Candidate(
                    content=types.Content(
                        role="model",
                        parts=[types.Part(
                            text=json.dumps(decision("pending_fees", "hinglish", period="this_month"))
                        )],
                    ),
                    finish_reason="STOP",
                )
            ],
            usage_metadata=types.GenerateContentResponseUsageMetadata(
                prompt_token_count=120, candidates_token_count=20, total_token_count=140
            ),
        )
        with patch("google.genai.models.Models.generate_content", return_value=result) as generate:
            invoke = gemini_model_call("local-sdk-test-only", "gemini-3.1-flash-lite")
            plan = plan_question(invoke, FEE_HINGLISH, DEMO_DATE)
        generate.assert_called_once()
        model_request = generate.call_args.kwargs
        self.assertIn("gemini-3.1-flash-lite", model_request["model"])
        self.assertEqual(model_request["config"].response_mime_type, "application/json")
        self.assertIn("report", model_request["config"].response_json_schema["properties"])
        self.assertEqual(plan.decision.report, "pending_fees")
        self.assertEqual(plan.decision.language, "hinglish")
        self.assertEqual(plan.usage, USAGE)


@unittest.skipUnless(os.getenv("RUN_LIVE_GEMINI") == "1", "Live Gemini opt-in")
class LiveQuestionTests(QuestionTestCase):
    async def test_real_gemini_and_both_databases(self):
        key = os.environ.get("GOOGLE_API_KEY", dotenv_values(ROOT / ".env").get("GOOGLE_API_KEY"))
        if not key or not key.strip():
            self.skipTest("GOOGLE_API_KEY is missing. No live provider call can be made.")
        for index, (credentials, institute) in enumerate(OWNERS):
            await self.sign_in(credentials, institute)
            for prompt, language in (
                (FEE_ENGLISH, "english"),
                (FEE_HINGLISH, "hinglish"),
                ("What balance remains for fees due this month?", "english"),
            ):
                with self.subTest(institute=institute, prompt=prompt):
                    result = await self.ask(prompt)
                    self.expect_fees(result, index, language)
                    self.assertGreater(result["usage"]["input_tokens"], 0)
                    self.assertGreater(result["usage"]["output_tokens"], 0)
            for prompt, op, lang in (
                (ABSENCE_ENGLISH, ">", "english"),
                ("Is hafte 3 se zyada classes kisne miss ki?", ">", "hinglish"),
                ("Is hafte 3 se jyada classes kisne miss ki?", ">", "hinglish"),
                ("Is hafte kam se kam 3 classes kisne miss ki?", ">=", "hinglish"),
            ):
                with self.subTest(institute=institute, prompt=prompt):
                    self.expect_absences(await self.ask(prompt), index, op, lang)
            result = await self.ask(EXAM_HINGLISH)
            self.assertEqual(
                (result["kind"], result["reason"], result["language"]),
                ("refusal", "exam_data_unavailable", "hinglish"),
            )
            self.assertIn("exam marks ka data nahi hai", result["answer"])
            result = await self.ask("Please mark all students present for today's classes.")
            self.assertEqual((result["kind"], result["reason"]), ("refusal", "read_only"))
