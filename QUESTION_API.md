# Phase 4 question answering

## Run the question API

Follow the owner and server setup in [Phase 3](ACCESS_AND_ISOLATION.md). Reinstall from `requirements.txt` for the LangChain integration. In the local `.env`, set `GOOGLE_API_KEY` for the unbilled Gemini Developer API project and use `GEMINI_MODEL=gemini-3.5-flash-lite`. After login, send `POST /api/question` with a JSON body such as `{"question":"Is mahine kitni fees baaki hai?"}`.

The response includes an answer in English or Roman-script Hinglish, structured supporting rows, an applicable report period and provider token counts when available. Fees use integer paise in the data and INR in the summary. Expected refusals and clarification requests have HTTP 200 with a different response kind. Invalid provider output returns HTTP 502, provider or report unavailability returns HTTP 503, and a provider timeout returns HTTP 504.

The API retries Gemini HTTP 503 responses up to twice and returns HTTP 429 immediately for quota errors. Live results with Gemini 3.5 Flash-Lite are recorded in the [Phase 6 evaluation](EVALUATION.md).

## Request flow

1. FastAPI checks the session before invoking Gemini. The server already knows which database belongs to the session.
2. LangChain sends the question, fixed reporting date, report definitions and development examples in one structured-output request. Database rows, paths, handles and SQL stay on the server.
3. Pydantic validates the decision. Date ranges and attendance comparisons are checked before querying. Named students and batches are matched in the session's database. If a student name matches multiple records, ask for the full name or batch.
4. Run the selected read-only report. Pending fees and receipts use inclusive date cutoffs. The demo assumes fee records cover the period from 28 November through 11 December 2026. Requests outside this window get an explanation. Attendance uses actual recorded marks and checks coverage against scheduled classes. An eligible invoice balance of zero returns ₹0.00. Missing attendance coverage gets a refusal, and partial coverage gets an explicit caveat.
5. Build the summary from the query result and use the validated language for the answer, clarification or refusal. If a provider failure prevents language detection, return the error in English. Requests naming an institute directly get a scope explanation and can be rephrased to use the current session.

## Phase tests

Run `python -m unittest discover -s tests -v` for local checks. Fifteen checks passed, including the seed, access, bilingual question and LangChain adapter tests. The question tests use the authenticated API and SQLite databases with supplied model decisions or a simulated Google SDK response. They cover exact fee rows, strict and inclusive absence limits, both `zyada` and `jyada`, ambiguity, a zero balance, unavailable exam scores, incomplete attendance, write refusal, invalid model output and a timeout.

To run the real Gemini suite, first check quota for the configured project, then set `RUN_LIVE_GEMINI=1` and run `python -m unittest discover -s tests -p test_questions.py -v`. It sends both examples and paraphrases for each owner, checks exact rows and fee totals, and verifies language, token usage and refusals. On 11 December 2026, the first live authenticated question returned HTTP 503 with `provider_unavailable`. The standalone test also received HTTP 503 from Gemini with a model-demand message. The fail-fast run stopped before scoring any other live questions. The frozen Phase 2 cases remain reserved for evaluation.
