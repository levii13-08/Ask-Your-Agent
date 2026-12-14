# Ask Your CRM file guide

The repository contains the browser interface, question API, synthetic dataset, evaluation runner, acceptance tests and reviewer instructions.

| File | Why it exists and where it fits |
|---|---|
| FILE_GUIDE.md | Explains file ownership and traces how the pieces work together for the walkthrough. |
| REPORTING_RULES.md | Records the demo calendar, report definitions, ambiguity rules, worked examples and Phase 1 test status. |
| MOCK_DATASETS.md | Records how to regenerate and test the mock databases, their verified totals and the frozen evaluation suite's coverage. |
| ACCESS_AND_ISOLATION.md | Explains local API setup, session and database isolation, and observed access test results. |
| QUESTION_API.md | Explains how to call the question API, how reports handle ambiguous or missing data, and how to run local and live tests. |
| BROWSER_WORKFLOW.md | Describes the owner workflow, row display rules and browser test results. |
| ACCEPTANCE.md | Records the final deterministic refusal and outage checks, clean-install verification and reviewer rehearsal. |
| README.md | Gives reviewers the tested setup, seed, run and test commands, model ID and first question. |
| DEMO.md | Gives the timed 3–5 minute recording plan, optional spoken example and the flow from login to report. |
| SUBMISSION.md | Records package checks and lists the links the applicant needs to record, share and submit. |
| VOICE_TESTS.md | Records browser and live planner checks for voice and the two physical-microphone steps still to verify. |
| requirements.txt | Pins the FastAPI runtime, LangChain Gemini adapter and HTTP test client. |
| .env.example | Documents the Gemini settings, two demo owner logins and HTTPS cookie setting. Secret fields start blank. |
| .gitignore | Excludes local secrets, Python caches, virtual environments and generated SQLite fixtures. |
| schema.sql | Defines the student, batch, invoice, payment, class and attendance relationships used by both institutes. |
| seed.py | Applies the shared schema, inserts the two institutes' deterministic fixture rows and writes the SQLite files. |
| tests/test_seed.py | Rebuilds fixtures in temporary directories and verifies integrity, totals, date cutoffs and attendance coverage. |
| data/institute_a.sqlite and data/institute_b.sqlite | Generated locally by the seed command. Each file contains one institute's records and is opened read-only by the app. |
| app/main.py | Serves the browser interface and exposes login, logout, session details, fee reports and the question endpoint. Resolves the authenticated institute to a fixed database path. |
| app/auth.py | Verifies credentials, manages sessions and maps each owner to a server-selected institute. |
| app/planner.py | Uses LangChain with Gemini 3.5 Flash-Lite to interpret English and Hinglish, including Hindi script from dictation, as a validated report decision. Handles ambiguity, unsupported requests and model failures. |
| app/reports.py | Opens the selected database read-only, resolves name filters and runs parameterized reports with attendance coverage checks. |
| app/answers.py | Runs the selected report, formats exact rows and totals into an English or Hinglish summary, and explains clarifications and refusals. |
| app/static/index.html | Provides the owner login, question form with optional dictation, example buttons, answer and semantic table. |
| app/static/style.css | Styles the workspace, microphone controls and responsive report tables. |
| app/static/app.js | Restores the session, sends confirmed questions, formats results and cancels active requests and dictation on sign-out. |
| app/static/voice.js | Adds live interim and final dictation to the question field, handles browser errors and opt-in event logging, and drops callbacks from cancelled recordings. |
| tests/test_app.py | Exercises the real login and report routes with temporary fixtures, checks session isolation, and verifies that failed write attempts leave both files intact. |
| tests/test_questions.py | Checks bilingual reports and error handling through the API, the LangChain response adapter with simulated SDK output, and the live Gemini path when enabled. |
| tests/test_browser.py | Verifies the owner workflow, narrow tables, display limits and stale response handling. Tests dictation in a real browser with simulated speech events and optionally a live Gemini planner. |
| eval/cases.json | Holds the 30 frozen evaluation questions with their institute, language, expected outcome and any equivalent-language pair. The later runner uses these labels. |
| eval/run.py | Runs the frozen questions through the authenticated app with Gemini, checks exact data and scope, and records accuracy, pair agreement and token counts. |
| tests/test_eval.py | Checks scoring, exact row comparison, refusal and quota handling, bilingual pair matching and cost calculation. |
| tests/test_acceptance.py | Replays Q25 and Q26 with simulated provider outages and valid decisions, and checks disclosure and database integrity. |
| eval/results/*.json | Keeps actual run metadata, every case outcome, and aggregate accuracy, safety and cost. Each full rerun creates a separate file. |
| EVALUATION.md | Records evaluation instructions, observed results and the method for estimating cost per 100 requests. |

## How a question becomes an answer

1. At setup, run `python seed.py` to apply the schema to each database and insert its institute's mock records. The Phase 2 notes document the results.
2. The owner signs in. The authentication module verifies the credentials and issues a session cookie. On every report or question, the API resolves the institute from the session.
3. For “Is hafte kin students ne 3 se zyada classes miss ki?” or its English equivalent, the planner receives the question, the supported report definitions and the reporting date. It returns an attendance report choice with a week filter, a strict greater-than comparison, a threshold of three and the reply language.
4. The server validates the decision. The reporting module opens the session's database read-only, computes the date range and counts recorded absences by student. A student with four absences qualifies. A student with three does not.
5. The API returns a summary and supporting rows derived from those results. The browser displays the period, units and row count alongside the answer. It shows up to 10 supporting rows and explains when the answer covers more rows than are shown.
6. The evaluation runner signs in through the same API, scores the frozen cases against their independent labels and saves the full run and metered usage.

