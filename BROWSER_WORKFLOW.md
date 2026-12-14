# Phase 5 browser workflow

Start the app using the [Phase 3 setup](ACCESS_AND_ISOLATION.md) and open `http://127.0.0.1:8000/`. Sign in with either demo owner. The workspace shows the authenticated institute and the demo reporting date. Select an example or enter a question in English or Hinglish, then select **Ask question**.

The result shows the answer, applicable period and supporting rows. Fees show INR and attendance shows a count of classes. The browser displays up to 10 rows and labels larger results as “Showing 10 of N rows.” The API computes the answer from all matching rows. Wide tables scroll within the result card on narrow screens. Signing out clears the question, answer and table immediately and discards any reply still in flight.

## Browser tests

Install the optional Playwright test dependency with `python -m pip install playwright`. Use `python -m playwright install chromium` or set `CRM_BROWSER_CHANNEL=msedge` to use an installed copy of Microsoft Edge. Set `RUN_BROWSER_TESTS=1` and run `python -m unittest discover -s tests -p test_browser.py -v`.

The tests launch a fresh browser against a temporary Uvicorn server and seeded SQLite files. They simulate model decisions while exercising actual HTTP, sessions, reports and rendering. They cover both owner logins, English fee and attendance questions, an unsupported question, Hinglish fee answers, 360-pixel table scrolling, a 16-row result with a 10-row display limit and logout during an in-flight question. Live Gemini verification is tracked separately in the [Phase 4 notes](QUESTION_API.md).

Both browser tests passed in headless Edge. Maple and Cedar displayed ₹3,000.00 and ₹4,300.00 with their own rows in English and Hinglish. The 16-row receipt test showed 10 rows and preserved the full ₹4,012.00 total. Signing out during a pending question and signing in as the other owner left the new owner's results on screen.
