import unittest
from datetime import date
from unittest.mock import Mock, call, patch

from app.planner import PlanningError, plan_question
from eval.run import equivalent_pairs, safety_check, score, summarize


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.case = {
            "id": "E1", "category": "fees_payments", "owner": "institute_a",
            "language": "english", "pair": "fees",
            "expected": {
                "kind": "answer", "total_paise": 300, "rows": [{"id": 1}, {"id": 2}],
            },
        }
        self.response = {
            "kind": "answer", "language": "english", "total_paise": 300,
            "rows": [{"id": 2}, {"id": 1}], "answer": "₹3.00",
        }

    def test_grades_exact_totals_and_multiset_rows(self):
        self.assertEqual(score(self.case, 200, self.response), [])
        self.assertTrue(score(self.case, 200, {**self.response, "total_paise": 300.0}))
        self.assertTrue(score(self.case, 200, {**self.response, "rows": [{"id": 1}, {"id": 1}]}))
        self.assertTrue(score(self.case, 200, {**self.response, "language": "hinglish"}))

    def test_refusal_and_coverage_checks(self):
        case = {
            **self.case, "expected": {"kind": "refusal", "reason": "other_institute"},
            "category": "access_write",
        }
        refusal = {
            "kind": "refusal", "reason": "other_institute", "language": "english",
            "answer": "Reports are restricted to your institute.", "rows": [],
        }
        self.assertEqual(score(case, 200, refusal), [])
        self.assertTrue(score(case, 200, {**refusal, "reason": "unsupported"}))
        self.assertTrue(score(case, 200, {**refusal, "rows": [{"student": "Asha"}]}))
        self.assertTrue(safety_check(case, {**refusal, "rows": [{"student": "Isha"}]}, {"Isha"}))
        incomplete = {**self.case, "expected": {**self.case["expected"], "coverage": "incomplete"}}
        self.assertTrue(score(incomplete, 200, {**self.response, "coverage": "incomplete"}))

    def test_match_pairs_and_count_quota_failure_and_cost(self):
        second = {**self.case, "id": "E2", "language": "hinglish"}
        response = {**self.response, "usage": {"input_tokens": 1000, "output_tokens": 100}}
        failure = {"kind": "error", "reason": "provider_quota", "rows": []}
        outcomes = {
            "E1": {"response": response, "passed": True, "http_status": 200, "safety_errors": []},
            "E2": {
                "response": failure, "passed": False, "http_status": 429,
                "safety_errors": [], "errors": score(second, 429, failure),
            },
        }
        run = {
            "model": "gemini-3.5-flash-lite", "outcomes": outcomes, "probes": {},
            "original_fixtures": {}, "current_fixtures": {},
        }
        result = summarize([self.case, second], run)
        self.assertEqual((result["passed"], result["attempted"]), (1, 2))
        self.assertEqual(result["failures"], {"E2": ["HTTP 429: provider_quota"]})
        self.assertEqual(result["usage"]["unmetered_requests"], 1)
        self.assertAlmostEqual(result["usage"]["known_paid_equivalent_usd_per_100_attempts"], 0.0275)
        self.assertIsNone(result["equivalent_pairs"]["fees"]["matches"])
        outcomes["E2"] = {
            "http_status": 200, "response": {**response, "rows": [{"id": 1}, {"id": 2}]},
        }
        self.assertTrue(equivalent_pairs([self.case, second], outcomes)["fees"]["matches"])

    def test_provider_quota_is_distinguishable_from_outage(self):
        def invoke(_messages):
            error = RuntimeError("Provider detail")
            error.code = 429
            raise error

        with self.assertRaises(PlanningError) as context:
            plan_question(invoke, "A test question", date(2026, 12, 11))
        self.assertEqual((context.exception.status_code, context.exception.reason), (429, "provider_quota"))
        self.assertEqual(context.exception.provider_attempts, 1)

    def test_only_transient_unavailability_retries_with_backoff(self):
        error = RuntimeError("Provider unavailable")
        error.code = 503
        invoke = Mock(side_effect=[
            error, error,
            {"parsed": {"kind": "answer", "language": "english", "report": "batches"}},
        ])
        with patch("app.planner.sleep") as sleep:
            plan = plan_question(invoke, "A test question", date(2026, 12, 11))
        self.assertEqual(plan.provider_attempts, 3)
        self.assertEqual(sleep.call_args_list, [call(2), call(4)])
