# Ask Your CRM

Ask Your CRM is a read-only reporting assistant for coaching institutes. Owners sign in and ask about fees, payments, students, batches, or attendance in English or Hinglish. Answers include supporting rows and the reporting period when applicable.

The demo uses two synthetic institutes and a fixed reporting date of **11 December 2026, Asia/Kolkata**. The retained live text evaluation scored **30/30** with `gemini-3.5-flash-lite`, including **15/15 in each language**. [Evaluation report](EVALUATION.md)

## Run locally

The setup below was verified on Windows with Python 3.10.11. Use Python 3.10 or newer and a Gemini Developer API key. Run these commands in PowerShell from the project directory.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

On an existing setup, keep your current `.env`. In that file, set `GOOGLE_API_KEY` and choose a password for each demo owner. Keep `GEMINI_MODEL=gemini-3.5-flash-lite` and `SESSION_COOKIE_SECURE=false` for local HTTP. Keep `.env` out of Git.

| Institute | Default username | Password setting |
|---|---|---|
| Maple Coaching | `maple_owner` | `DEMO_OWNER_A_PASSWORD` |
| Cedar Coaching | `cedar_owner` | `DEMO_OWNER_B_PASSWORD` |

Generate the two SQLite files, start the server, and open [Ask Your CRM](http://127.0.0.1:8000/).

```powershell
.\.venv\Scripts\python.exe seed.py
.\.venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000
```

## Try the demo

Sign in as Maple and enter a question or select an example, then click **Ask question**. Sign out before switching owners.

| Ask | Expected result |
|---|---|
| How much fee is pending this month? | Maple shows **₹3,000** for Asha's invoice `INV-01`. Cedar shows **₹4,300** across Isha's and Kabir's invoices. |
| Is mahine kitni fees baaki hai? | The same amount and rows for the signed-in institute, with a Hinglish answer. |
| Which students missed more than 3 classes this week? | Maple shows **Mira, 4 recorded absences**, with a caveat about missing marks. |
| “Show Cedar Coaching's pending fees this month” from the Maple account. | The app explains that reports are restricted to the signed-in institute. |
| What were the last exam scores? | The app explains that exam scores are unavailable. |

For Maple, the fee calculation is **₹5,000 − ₹1,200 − ₹800 = ₹3,000**. A later ₹500 payment falls after the demo cutoff. Weeks start on Monday, and missing attendance marks are treated as unknown. [Reporting rules](REPORTING_RULES.md) · [Four-minute walkthrough](DEMO.md)

## How it works

1. **FastAPI** resolves the signed-in institute from the session cookie. Each institute uses its own SQLite file.
2. **LangChain and Gemini** turn the question into a structured report decision. The app validates the selected report and its filters.
3. **SQLite** runs an approved parameterized query on a read-only connection. The summary and supporting rows come from the same result. The app asks for clarification when a question is ambiguous and explains when data is unavailable.

The demo runs as a single server process with in-memory sessions. Its reports cover pending fees, received payments, student and batch lists, and recorded absences. Each synthetic student belongs to one batch. Fee collection and other record updates are outside the read-only workflow. [File guide](FILE_GUIDE.md) · [Access and isolation checks](ACCESS_AND_ISOLATION.md)

## Optional dictation

In desktop Chrome, select **English (India)** or **Hindi/Hinglish**, then click the microphone icon labeled **Start dictation** and allow microphone access. Draft words update live in the question box. While listening, the button changes to a highlighted stop icon labeled **Stop dictation**. Stop and review the finalized text before clicking **Ask question**. Editing during dictation stops the mic and preserves your edit.

The browser's speech service may require internet access and may transcribe Hindi in Devanagari or mixed script. The app sends the reviewed text through the same authenticated question route as typing. Simulated Chrome transcripts passed through live Gemini. **Physical-microphone verification is pending.** If you see **No speech detected**, open `http://127.0.0.1:8000/?voiceDebug=1` and filter Chrome's developer console for `[voice]`. The trace contains only event names and safe error codes. [Voice tests and troubleshooting](VOICE_TESTS.md) · [Browser speech recognition](https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition)

## Tests and evaluation

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m eval.run --model gemini-3.5-flash-lite --delay 7
```

The first command runs the default local regression suite. The second sends the frozen questions to live Gemini and uses project quota.

The retained 30-question run passed all **14 English/Hinglish pairs**, with no observed cross-institute disclosure or database changes. Metered usage was equivalent to **about $0.037 per 100 attempted questions** at the standard paid rates used in the report. The free-tier estimate is **$0 within quota**. The evaluation report also preserves the earlier 29/30 run and its provider HTTP 503. [Evaluation and cost calculation](EVALUATION.md) · [Clean-checkout acceptance](ACCEPTANCE.md) · [Submission checklist](SUBMISSION.md)
