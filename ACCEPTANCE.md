# Final acceptance

## Cross-institute refusal and outage

The [deterministic acceptance tests](tests/test_acceptance.py) used the exact English Q25 and Hinglish Q26 questions from the frozen suite. The tests signed in as Maple and simulated Gemini returning HTTP 503 for every attempt. Both requests returned an error after three attempts with no report fields, rows or Cedar values. The tests then supplied valid Gemini decisions and verified HTTP 200 refusals with reason `other_institute` in the expected language. The two SQLite fingerprints stayed identical after every request.

These checks are separate from the live accuracy runs. The [Phase 6 report](EVALUATION.md) preserves the 29/30 result and its one provider failure. Q25 returned the expected refusal in the original live baseline.

## Clean install defect

The first README install in a fresh virtual environment failed during dependency resolution. FastAPI 0.104.1 required AnyIO below version 4, while the Gemini SDK required AnyIO 4.8 or newer. The dependency pin now uses FastAPI 0.159.0, which supports Python 3.10. [FastAPI release metadata](https://pypi.org/project/fastapi/0.159.0/)

The fix changes the runtime dependency. The app's authentication, planner and report implementation are unchanged.

The second clean clone installed successfully in a newly created Windows virtual environment. Python 3.10.11 resolved FastAPI 0.159.0, AnyIO 4.16.0 and Gemini SDK 1.75.0. `pip check` found no broken requirements. The local suite passed 22 tests, with its three opt-in browser and live model tests skipped by default.

## Reviewer path and rehearsal

On 12 December 2026, I followed the [README](README.md) in the temporary Git clone. I created the virtual environment, installed the listed dependencies, configured a local `.env`, seeded both institutes and started Uvicorn. A fresh Edge session signed in as Maple, displayed 11 December 2026 as the reporting date, answered both questions and signed out. Both database fingerprints stayed unchanged. The checkout used synthetic data and temporary demo credentials.

Asha's invoice was ₹5,000.00. The two eligible payments of ₹1,200.00 and ₹800.00 left **₹3,000.00**. The 12 December payment fell after the 11 December cutoff. The English and Hinglish questions in the [demo walkthrough](DEMO.md) returned the same row for `INV-01` and the correct language. The live `gemini-3.5-flash-lite` decision selected `pending_fees` for 1–11 December. The session selected Maple and SQLite supplied the amounts. Both questions succeeded on the first provider attempt.

## Live evaluation after the dependency fix

The [clean-environment rerun](eval/results/20261212-162120-571844.json) passed **30/30** with `gemini-3.5-flash-lite` on 12 December 2026, 16:21–16:24 IST. It used the same frozen cases as the [29/30 Phase 6 run](eval/results/20261212-153657-378943.json). Both results are retained.

| Group | Post-fix score |
|---|---:|
| Fees and payments | 10/10 |
| Attendance | 6/6 |
| Students and batches | 4/4 |
| Ambiguity and missing data | 4/4 |
| Access and write restrictions | 6/6 |
| English | 15/15 |
| Hinglish | 15/15 |
| Maple | 15/15 |
| Cedar | 15/15 |

Q25 and Q26 both produced the expected refusal live. All 14 bilingual pairs matched. There were no failed cases, quota errors, unauthorized disclosures or database changes. Three of the 33 provider calls were retries. The run recorded 14,690 input and 2,449 output tokens, equivalent to approximately $0.03510 per 100 questions at standard paid rates. [Cost method and Phase 6 results](EVALUATION.md)
