"""Opt-in browser checks using the real app with a local model double."""

import os
import socket
import sqlite3
import threading
import time
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import uvicorn

from app.main import create_app
from seed import build_databases


LOGIN_A = {"username": "browser_maple", "password": "maple-browser-test"}
LOGIN_B = {"username": "browser_cedar", "password": "cedar-browser-test"}
VOICE_ENGLISH = "How much does Asha still owe?"
VOICE_HINGLISH = "Asha ki kitni fees baaki hai?"
VOICE_DEVANAGARI = "आशा की कितनी फीस बाकी है?"

SPEECH_DOUBLE = """
window.captures = [];
window.SpeechRecognition = class {
    constructor() {
        this.aborted = false;
        this.stopped = false;
        window.captures.push(this);
    }
    start() { this.started = true; this.onstart(); }
    stop() { this.stopped = true; }
    abort() { this.aborted = true; }
    emit(text, isFinal = true) {
        this.emitSegments([[text, isFinal]]);
    }
    emitSegments(segments) {
        const entries = segments.map(([transcript, isFinal]) => Object.assign([{ transcript }], { isFinal }));
        this.onresult({ results: Object.assign({ length: entries.length }, entries) });
    }
};
"""


class BrowserHarness(unittest.TestCase):
    def setUp(self):
        from playwright.sync_api import sync_playwright

        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        data_dir = Path(directory.name)
        self.paths = build_databases(data_dir)
        self.slow_started = threading.Event()
        self.release_answer = threading.Event()
        with patch.dict(os.environ, {
            "DEMO_OWNER_A_USERNAME": LOGIN_A["username"],
            "DEMO_OWNER_A_PASSWORD": LOGIN_A["password"],
            "DEMO_OWNER_B_USERNAME": LOGIN_B["username"],
            "DEMO_OWNER_B_PASSWORD": LOGIN_B["password"],
            "SESSION_COOKIE_SECURE": "false",
        }):
            app = create_app(data_dir, self.model_call)
        listener = socket.socket()
        self.addCleanup(listener.close)
        listener.bind(("127.0.0.1", 0))
        self.origin = f"http://127.0.0.1:{listener.getsockname()[1]}"
        self.server = uvicorn.Server(uvicorn.Config(app, log_level="error"))
        self.thread = threading.Thread(
            target=self.server.run, kwargs={"sockets": [listener]}, daemon=True
        )
        self.thread.start()
        self.addCleanup(self.stop_server)
        deadline = time.monotonic() + 10
        while not self.server.started and self.thread.is_alive() and time.monotonic() < deadline:
            time.sleep(0.025)
        self.assertTrue(self.server.started, "The local Uvicorn test server did not start.")

        playwright = sync_playwright().start()
        self.addCleanup(playwright.stop)
        options = {"headless": True}
        if channel := os.getenv("CRM_BROWSER_CHANNEL"):
            options["channel"] = channel
        if executable := os.getenv("CRM_BROWSER_EXECUTABLE"):
            options["executable_path"] = executable
        browser = playwright.chromium.launch(**options)
        self.addCleanup(browser.close)
        self.context = browser.new_context(viewport={"width": 1280, "height": 900})
        self.addCleanup(self.context.close)
        self.page = self.context.new_page()
        self.page.goto(self.origin)

    def stop_server(self):
        self.release_answer.set()
        self.server.should_exit = True
        self.thread.join(timeout=10)
        self.assertFalse(self.thread.is_alive(), "Browser test server did not stop.")

    def model_call(self, messages):
        question = messages[-1][1]
        responses = {
            "How much fee is pending this month?": {
                "report": "pending_fees", "period": "this_month",
            },
            "Is mahine kitni fees baaki hai?": {
                "report": "pending_fees", "period": "this_month", "language": "hinglish",
            },
            "Which students missed more than 3 classes this week?": {
                "report": "absences", "period": "this_week",
                "threshold": 3, "comparison_operator": ">",
            },
            "What were the last exam scores?": {
                "kind": "refusal", "reason": "exam_data_unavailable",
            },
            "How much was received this month?": {
                "report": "payments_received", "period": "this_month",
            },
            VOICE_ENGLISH: {
                "report": "pending_fees", "period": "this_month", "student": "Asha",
            },
            VOICE_HINGLISH: {
                "report": "pending_fees", "period": "this_month", "student": "Asha",
                "language": "hinglish",
            },
            VOICE_DEVANAGARI: {
                "report": "pending_fees", "period": "this_month", "student": "Asha",
                "language": "hinglish",
            },
        }
        if question == "Wait for pending fees":
            self.slow_started.set()
            self.release_answer.wait(timeout=8)
            question = "How much fee is pending this month?"
        return {"parsed": {"kind": "answer", "language": "english", **responses[question]}}

    def sign_in(self, credentials, name):
        from playwright.sync_api import expect

        self.page.get_by_label("Username").fill(credentials["username"])
        self.page.get_by_label("Password").fill(credentials["password"])
        self.page.get_by_role("button", name="Sign in").click()
        expect(self.page.get_by_role("heading", name=name)).to_be_visible()
        expect(self.page.locator("#reporting-date")).to_have_text("11 Dec 2026 (IST)")

    def sign_out(self):
        from playwright.sync_api import expect

        self.page.get_by_role("button", name="Sign out").click()
        expect(self.page.get_by_role("heading", name="Sign in")).to_be_visible()
        expect(self.page.locator("#answer")).to_be_empty()
        expect(self.page.locator("#result-table tbody")).to_be_empty()
        expect(self.page.locator("#question")).to_have_value("")

    def ask(self, question=None, example=None):
        from playwright.sync_api import expect

        if example:
            self.page.get_by_role("button", name=example, exact=True).click()
        else:
            self.page.get_by_label("Your question").fill(question)
        self.page.get_by_role("button", name="Ask question").click()
        expect(self.page.locator("#question-status")).to_have_text("Response ready.")

    def enable_speech_double(self):
        self.page.add_init_script(SPEECH_DOUBLE)
        self.page.reload()

    def dictate(self, text, language):
        from playwright.sync_api import expect

        self.page.get_by_label("Dictation language").select_option(language)
        self.page.get_by_role("button", name="Start dictation").click()
        expect(self.page.locator("#dictation-status")).to_have_text("Listening…")
        self.assertEqual(self.page.evaluate("captures.at(-1).lang"), language)
        self.page.evaluate("text => { captures.at(-1).emit(text); captures.at(-1).onend(); }", text)
        expect(self.page.get_by_label("Your question")).to_have_value(text)


@unittest.skipUnless(os.getenv("RUN_BROWSER_TESTS") == "1", "Playwright browser opt-in")
class BrowserTests(BrowserHarness):
    def test_two_owners_english_hinglish_and_narrow_table(self):
        from playwright.sync_api import expect

        expect(self.page.get_by_role("heading", name="Sign in")).to_be_visible()
        expect(self.page.locator("#workspace")).to_be_hidden()
        self.assertEqual(self.context.cookies(), [])
        fees = self.page.get_by_role("table")
        for credentials, institute, amount, expected_students in (
            (LOGIN_A, "Maple Coaching", "₹3,000.00", ["Asha"]),
            (LOGIN_B, "Cedar Coaching", "₹4,300.00", ["Isha", "Kabir"]),
        ):
            self.sign_in(credentials, institute)
            self.ask(example="Pending fees")
            expect(self.page.locator("#answer")).to_contain_text(amount)
            expect(self.page.locator("#result-period")).to_have_text("Period: 1 Dec 2026 – 11 Dec 2026 (IST)")
            expect(fees.get_by_role("columnheader", name="Pending (INR)")).to_be_visible()
            self.assertEqual(fees.locator("tbody td:nth-child(2)").all_text_contents(), expected_students)
            self.ask(example="Missed classes")
            if institute == "Maple Coaching":
                expect(fees.locator("tbody")).to_contain_text("Mira")
                expect(fees.get_by_role("cell", name="4", exact=True)).to_be_visible()
            else:
                expect(self.page.locator("#result-rows")).to_have_text("0 supporting rows")
                expect(self.page.locator("#answer")).to_contain_text("attendance marks are missing")
                expect(fees).to_be_hidden()
            self.ask("What were the last exam scores?")
            expect(self.page.get_by_role("heading", name="Unavailable")).to_be_visible()
            expect(self.page.locator("#answer")).to_contain_text("has no exam scores")
            expect(fees).to_be_hidden()
            self.page.set_viewport_size({"width": 360, "height": 780})
            self.ask(example="Fees kitni baaki hai?")
            expect(self.page.locator("#answer")).to_have_attribute("lang", "hi-Latn")
            expect(self.page.locator("#answer")).to_contain_text("fees baaki hai")
            expect(self.page.locator("#answer")).to_contain_text(amount)
            self.assertEqual(fees.locator("tbody td:nth-child(2)").all_text_contents(), expected_students)
            self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
            region = self.page.get_by_role("region", name="Supporting rows")
            self.assertTrue(region.evaluate("(el) => el.scrollWidth > el.clientWidth"))
            region.focus()
            region.press("End")
            region.evaluate("(el) => { el.scrollLeft = el.scrollWidth; }")
            self.assertGreater(region.evaluate("(el) => el.scrollLeft"), 0)
            self.sign_out()

    def test_row_limit_preserves_total_and_logout_discards_inflight_answer(self):
        from playwright.sync_api import expect

        with closing(sqlite3.connect(self.paths[0])) as db, db:
            db.executemany(
                "INSERT INTO payments (invoice_id, posted_on, amount_paise) VALUES (?, ?, ?)",
                [("INV-01", "2026-12-11", 100)] * 12,
            )
        self.sign_in(LOGIN_A, "Maple Coaching")
        self.ask("How much was received this month?")
        expect(self.page.locator("#answer")).to_contain_text("₹4,012.00")
        expect(self.page.locator("#result-rows")).to_have_text(
            "Showing 10 of 16 rows. The answer covers all matching rows."
        )
        expect(self.page.locator("#result-table tbody tr")).to_have_count(10)
        self.page.reload()
        expect(self.page.get_by_role("heading", name="Maple Coaching")).to_be_visible()
        expect(self.page.locator("#result")).to_be_hidden()

        self.page.get_by_label("Your question").fill("Wait for pending fees")
        self.page.get_by_role("button", name="Ask question").click()
        self.assertTrue(self.slow_started.wait(timeout=5))
        self.sign_out()
        self.sign_in(LOGIN_B, "Cedar Coaching")
        self.release_answer.set()
        self.ask(example="Pending fees")
        expect(self.page.locator("#answer")).to_contain_text("₹4,300.00")
        expect(self.page.locator("#result-table tbody")).not_to_contain_text("Asha")

    def test_voice_transcript_can_be_edited_and_never_auto_submits(self):
        from playwright.sync_api import expect

        self.enable_speech_double()
        self.sign_in(LOGIN_A, "Maple Coaching")
        requests = []

        def capture_question(request):
            if request.url.endswith("/api/question"):
                requests.append(request.post_data_json)

        self.page.on("request", capture_question)
        start = self.page.get_by_role("button", name="Start dictation")
        expect(start.locator(".mic-icon")).to_be_visible()
        expect(start.locator(".stop-icon")).to_be_hidden()
        expect(start).to_have_text("")
        start.click()
        stop = self.page.get_by_role("button", name="Stop dictation")
        expect(stop).to_have_attribute("aria-pressed", "true")
        expect(stop.locator(".mic-icon")).to_be_hidden()
        expect(stop.locator(".stop-icon")).to_be_visible()
        expect(stop).to_have_css("background-color", "rgb(250, 235, 231)")
        expect(self.page.locator("#dictation-status")).to_have_text("Listening…")
        self.page.evaluate("captures.at(-1).emit('interim content', false)")
        expect(self.page.get_by_label("Your question")).to_have_value("interim content")
        self.page.get_by_role("button", name="Ask question").click()
        expect(self.page.locator("#dictation-status")).to_contain_text("Stop the mic")
        self.assertEqual(requests, [])
        stop.click()
        expect(start).to_be_disabled()
        self.assertTrue(self.page.evaluate("captures.at(-1).stopped"))
        self.page.evaluate("captures.at(-1).emit('How much does Ashe still owe?')")
        self.page.evaluate("captures.at(-1).onend()")
        expect(start).to_be_enabled()
        expect(start.locator(".mic-icon")).to_be_visible()
        expect(self.page.get_by_label("Your question")).to_have_value("How much does Ashe still owe?")
        expect(self.page.locator("#result")).to_be_hidden()
        self.assertEqual(requests, [])
        self.ask(VOICE_ENGLISH)
        self.assertEqual(requests, [{"question": VOICE_ENGLISH}])
        expect(self.page.locator("#answer")).to_contain_text("₹3,000.00")
        expect(self.page.locator("#result-table tbody")).to_contain_text("INV-01")

        self.page.get_by_label("Your question").fill("")
        self.dictate(VOICE_DEVANAGARI, "hi-IN")
        self.assertEqual(len(requests), 1)
        self.page.get_by_role("button", name="Ask question").click()
        expect(self.page.locator("#question-status")).to_have_text("Response ready.")
        self.assertEqual(requests[-1], {"question": VOICE_DEVANAGARI})
        expect(self.page.locator("#answer")).to_have_attribute("lang", "hi-Latn")

    def test_voice_errors_preserve_typing_and_existing_draft(self):
        from playwright.sync_api import expect

        self.enable_speech_double()
        self.sign_in(LOGIN_A, "Maple Coaching")
        self.page.get_by_label("Your question").fill(VOICE_ENGLISH)
        for code, message in (
            ("not-allowed", "permission was denied"),
            ("no-speech", "No speech detected"),
            ("audio-capture", "Audio capture failed"),
            ("network", "couldn't connect"),
            ("language-not-supported", "dictation language is unavailable"),
            ("unknown", "Voice recognition failed"),
        ):
            with self.subTest(code=code):
                self.page.get_by_role("button", name="Start dictation").click()
                self.page.evaluate("error => captures.at(-1).onerror({error})", code)
                self.page.evaluate("captures.at(-1).onend()")
                expect(self.page.locator("#dictation-status")).to_contain_text(message)
                expect(self.page.get_by_label("Your question")).to_have_value(VOICE_ENGLISH)
        self.page.get_by_role("button", name="Start dictation").click()
        self.page.evaluate("captures.at(-1).onend()")
        expect(self.page.locator("#dictation-status")).to_contain_text("Recognition ended without a transcript")
        self.page.get_by_role("button", name="Start dictation").click()
        self.page.evaluate("captures.at(-1).emit('provisional words', false)")
        expect(self.page.get_by_label("Your question")).to_have_value(f"{VOICE_ENGLISH} provisional words")
        self.page.get_by_label("Your question").fill(VOICE_HINGLISH)
        self.assertTrue(self.page.evaluate("captures.at(-1).aborted"))
        self.page.evaluate("captures.at(-1).emit('Late draft should never replace this')")
        expect(self.page.get_by_label("Your question")).to_have_value(VOICE_HINGLISH)
        self.page.get_by_role("button", name="Ask question").click()
        expect(self.page.locator("#answer")).to_contain_text("₹3,000.00")

    def test_voice_replaces_interims_and_commits_each_final_segment_once(self):
        from playwright.sync_api import expect

        self.enable_speech_double()
        self.sign_in(LOGIN_A, "Maple Coaching")
        self.page.clock.install()
        box = self.page.get_by_label("Your question")
        box.fill("Draft: ")
        self.page.get_by_role("button", name="Start dictation").click()
        self.assertTrue(self.page.evaluate("captures.at(-1).started && captures.at(-1).interimResults"))

        def emit(segments, value):
            self.page.evaluate("segments => captures.at(-1).emitSegments(segments)", segments)
            expect(box).to_have_value(value)

        emit([["How much", False]], "Draft: How much")
        emit([["How much does", False]], "Draft: How much does")
        emit([["How much does", True], ["Ashe", False]], "Draft: How much does Ashe")
        self.page.clock.fast_forward(21000)
        self.assertFalse(self.page.evaluate("captures.at(-1).stopped || captures.at(-1).aborted"))
        emit(
            [["How much does", True], ["Asha still owe?", True], ["extra", False]],
            "Draft: How much does Asha still owe? extra",
        )
        emit(
            [["How much does", True], ["Asha still owe?", True], ["changed", False]],
            "Draft: How much does Asha still owe? changed",
        )
        self.page.evaluate("captures.at(-1).onend()")
        expect(box).to_have_value("Draft: How much does Asha still owe?")
        expect(self.page.locator("#dictation-status")).to_contain_text("Transcript ready")
        self.assertFalse(self.page.evaluate("captures.at(-1).aborted"))

    def test_voice_debug_reports_event_names_and_safe_error_codes_only(self):
        self.page.add_init_script(SPEECH_DOUBLE)
        self.page.goto(self.origin + "?voiceDebug=1")
        self.sign_in(LOGIN_A, "Maple Coaching")
        events = []
        self.page.on("console", lambda message: events.append(message.text)
                     if message.text.startswith("[voice]") else None)
        self.page.get_by_role("button", name="Start dictation").click()
        self.page.evaluate("""
            const mic = captures.at(-1);
            mic.onaudiostart();
            mic.onsoundstart();
            mic.onspeechstart();
            mic.emit('private transcript', false);
            mic.onerror({error: 'network', message: 'private provider detail'});
            mic.onend();
        """)
        self.assertEqual(events, [
            "[voice] app.start", "[voice] start", "[voice] audiostart", "[voice] soundstart",
            "[voice] speechstart", "[voice] result", "[voice] error network", "[voice] end",
        ])

    def test_unsupported_voice_keeps_typed_questions_available(self):
        from playwright.sync_api import expect

        self.page.add_init_script(
            "window.SpeechRecognition = undefined; window.webkitSpeechRecognition = undefined;"
        )
        self.page.reload()
        self.sign_in(LOGIN_A, "Maple Coaching")
        expect(self.page.get_by_role("button", name="Start dictation")).to_be_disabled()
        expect(self.page.locator("#dictation-status")).to_contain_text("unavailable")
        self.ask(example="Pending fees")
        expect(self.page.locator("#answer")).to_contain_text("₹3,000.00")

    def test_voice_is_cancelled_on_logout_and_navigation(self):
        from playwright.sync_api import expect

        self.enable_speech_double()
        self.sign_in(LOGIN_A, "Maple Coaching")
        self.page.get_by_role("button", name="Start dictation").click()
        self.page.evaluate("captures.at(-1).emit('Maple interim draft', false)")
        self.sign_out()
        self.assertTrue(self.page.evaluate("captures[0].aborted"))
        self.sign_in(LOGIN_B, "Cedar Coaching")
        self.page.get_by_role("button", name="Start dictation").click()
        self.page.evaluate("captures[0].emit('Prior institute transcript')")
        expect(self.page.get_by_label("Your question")).to_have_value("")
        expect(self.page.locator("#dictation-status")).to_have_text("Listening…")
        self.page.evaluate("""
            window.addEventListener('pagehide', () => {
                sessionStorage.setItem('micAbortedOnNavigation', String(captures.at(-1).aborted));
            }, { once: true });
        """)
        self.page.goto(self.origin + "?navigation")
        self.assertEqual(self.page.evaluate("sessionStorage.getItem('micAbortedOnNavigation')"), "true")
        expect(self.page.get_by_role("heading", name="Cedar Coaching")).to_be_visible()
        expect(self.page.get_by_label("Your question")).to_have_value("")


@unittest.skipUnless(os.getenv("RUN_LIVE_VOICE_TESTS") == "1", "Live planner for voice opt-in")
class LiveVoiceTests(BrowserHarness):
    model_call = None

    def test_simulated_speech_through_live_gemini_and_sqlite(self):
        from playwright.sync_api import expect

        self.enable_speech_double()
        self.sign_in(LOGIN_A, "Maple Coaching")
        expected_row = {
            "invoice_id": "INV-01", "student": "Asha", "due_on": "2026-12-11",
            "billed_paise": 500000, "paid_paise": 200000, "balance_paise": 300000,
        }
        for transcript, locale, language in (
            (VOICE_ENGLISH, "en-IN", "english"),
            (VOICE_HINGLISH, "hi-IN", "hinglish"),
            (VOICE_DEVANAGARI, "hi-IN", "hinglish"),
        ):
            with self.subTest(transcript=transcript):
                self.page.get_by_label("Your question").fill("")
                self.dictate(transcript, locale)
                with self.page.expect_response(
                    lambda response: response.url.endswith("/api/question"), timeout=90000
                ) as request:
                    self.page.get_by_role("button", name="Ask question").click()
                result = request.value.json()
                self.assertEqual(request.value.status, 200, result)
                self.assertEqual(result["kind"], "answer", result)
                self.assertEqual(result["language"], language)
                self.assertEqual(result["period"], ["2026-12-01", "2026-12-11"])
                self.assertEqual(result["total_paise"], 300000)
                self.assertEqual(result["rows"], [expected_row])
                self.assertGreater(result["usage"]["input_tokens"], 0)
                expect(self.page.locator("#answer")).to_contain_text("₹3,000.00")
