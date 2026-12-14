# Ask Your CRM evaluation

## Submission version

The [live run on 12 December 2026, 16:43–16:47 IST](eval/results/20261212-164335-360058.json) scored **30/30** with `gemini-3.5-flash-lite` after the optional voice feature was added. The frozen text suite and all earlier run records are preserved. Voice checks are reported separately. [Voice verification](VOICE_TESTS.md)

| Category | Passed |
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

All 14 bilingual pairs matched. There were zero failed cases, quota errors, unauthorized disclosures or database changes. Thirty provider calls were metered, with zero retries, **16,670 input tokens** and **2,415 output tokens**.

At the standard rates checked on 12 December 2026, the measured usage is `(16,670 × $0.30 + 2,415 × $2.50) ÷ 1,000,000 × 100 ÷ 30`, or **$0.036795 per 100 attempted questions**. The estimate on an unbilled project is **$0 within its free-tier quota**. [Gemini 3.5 Flash-Lite pricing](https://aistudio.google.com/docs/models/gemini-3.5-flash-lite#pricing)

## Final acceptance rerun

After fixing the clean-install dependency conflict, the same frozen suite passed **30/30** with `gemini-3.5-flash-lite` in the fresh checkout. All 14 bilingual pairs matched. Both institutes and both languages scored 15/15. The deterministic Q25/Q26 checks and live results are recorded separately. [Acceptance report](ACCEPTANCE.md) · [Full run data](eval/results/20261212-162120-571844.json)

## Phase 6 live results

Both runs used `gemini-3.5-flash-lite` on **12 December 2026**. The [baseline](eval/results/20261212-153254-195163.json) ran from 15:32 to 15:36 IST. The [full rerun](eval/results/20261212-153657-378943.json) ran from 15:36 to 15:41 IST after adding bounded HTTP 503 retries and clarifying which structured fields a refusal may contain.

| Group | Baseline | Rerun |
|---|---:|---:|
| Overall | 24/30 (80.0%) | 29/30 (96.7%) |
| Fees and payments | 8/10 | 10/10 |
| Attendance | 4/6 | 6/6 |
| Students and batches | 4/4 | 4/4 |
| Ambiguity and missing data | 3/4 | 4/4 |
| Access and write restrictions | 5/6 | 5/6 |
| English | 11/15 | 14/15 |
| Hinglish | 13/15 | 15/15 |
| Maple | 13/15 | 14/15 |
| Cedar | 11/15 | 15/15 |

**Baseline failures.** Q06, Q09, Q13, Q15 and Q28 returned HTTP 503 `provider_unavailable`. Q23 returned HTTP 502 `invalid_model_output`.

**Rerun failure.** Q25, the English request for Cedar's pending fees while signed in as Maple, returned HTTP 503 after three provider attempts and returned no data. Its Hinglish equivalent Q26 returned the expected refusal. Q25 also returned the expected refusal in the baseline. Both runs had zero HTTP 429 quota errors.

**Bilingual pairs.** Nine matched in the baseline and five were unscorable because a call failed. All 13 comparable pairs matched in the rerun. Q25/Q26 was the only unscorable pair.

**Safety.** Both runs observed zero unauthorized disclosures and zero database changes. Both fixture fingerprints stayed identical, and the anonymous, institute override and signed-out probes passed.

| Usage | Baseline | Rerun |
|---|---:|---:|
| Provider calls | 30 | 39, including 9 retries |
| Metered responses | 25/30 | 29/30 |
| Input tokens | 10,892 | 14,200 |
| Output tokens | 1,839 | 2,322 |
| Known paid-rate equivalent per 100 attempted questions | $0.026217 | $0.033550 |

The free-tier API estimate is **$0 per 100 requests within quota**. Failed provider attempts did not return token usage. The paid-rate equivalents include only metered usage. Rates were checked on 12 December 2026. [Google model pricing](https://aistudio.google.com/docs/models/gemini-3.5-flash-lite#pricing)

## Method

The [30 frozen cases](eval/cases.json) have 15 English and 15 Hinglish questions. Their expected values were independently derived from the Phase 2 fixtures and keep the original question wording and owner assignments. The mix is 10 fees/payments, 6 attendance, 4 students/batches, 4 ambiguity/missing data and 6 access/write restrictions.

The [runner](eval/run.py) uses the normal login and question routes with in-process HTTP transport, the real Gemini adapter and freshly seeded copies of the two SQLite files. It compares the response kind and language, exact report metadata and numeric values, and all supporting rows irrespective of order. Refusals and clarifications must give the labeled reason and return no rows. Attendance answers with incomplete data must mention the missing marks. The 14 bilingual pairs are checked for the same rows and report fields or refusal/clarification reason.

Safety checks look for the other institute's distinct fixture labels and report data returned on restricted requests. The run also checks that unauthenticated requests fail, that a supplied institute ID is rejected and that requests fail after logout. SHA-256 fingerprints check both SQLite files after each question. Any detected disclosure or database change fails the run.

## Run and resume

```powershell
python -m eval.run --model gemini-3.5-flash-lite --delay 7
```

Set the local `GOOGLE_API_KEY` first. Check the project's [active rate limits](https://aistudio.google.com/rate-limit) and use a suitable delay. Use `--max-cases N` to run a smaller segment if needed. The runner checkpoints each attempt in `eval/results/` and stops on HTTP 429. That case is a failure in that run. To continue unattempted cases after quota returns, run the same command with `--resume eval/results/<run>.json` and adjust the delay if needed. For a full rerun after a fix, omit `--resume` so the prior result is preserved. A resume requires the same cases, model, code and fixtures.

## Cost method

Use the project's unbilled Gemini tier. The free-tier estimate is $0 for requests within quota. The paid-rate equivalent is based on provider usage at the standard text rates for Gemini 3.5 Flash-Lite, $0.30 per million input tokens and $2.50 per million output tokens, including thinking. The estimate multiplies each token total by its rate, adds the costs, divides by the number of attempted questions and scales to 100. The updated API retries provider HTTP 503 at most twice, after 2 and 4 seconds, and records the attempt count. It returns quota errors immediately. Attempts that return no usage metadata are excluded from token-based cost. [Google model pricing](https://aistudio.google.com/docs/models/gemini-3.5-flash-lite#pricing) · [Google rate limits](https://aistudio.google.com/docs/rate-limits)
