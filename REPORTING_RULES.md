# Phase 1 reporting rules

Display **Demo reporting date: 11 December 2026 (IST)** next to the question input and include the relevant reporting period in each answer. Use this fixed date in the demo, seed data and evaluation. Interpret calendar dates in Asia/Kolkata. Weeks start Monday, so “this week” covers 7–11 December 2026 through the demo date. “This month” covers 1–11 December 2026 through the demo date. Both endpoints are inclusive.

## Fees pending this month

Include invoices due from the first day of the demo month through the demo date. Subtract all payments allocated to each invoice and posted on or before that date, including earlier payments. Floor the balance at zero per invoice, then sum the positive balances. Show one supporting row per outstanding invoice with student, due date, amount billed, amount paid by the cutoff and balance. Use integer paise for arithmetic and display INR amounts to two decimals.

### Hand calculation

| Invoice | Student | Due | Billed | Payments posted by 11 Dec | Outstanding |
|---|---|---|---:|---:|---:|
| INV-01 | Asha | 11 Dec | ₹5,000.00 | ₹1,200.00 on 3 Dec + ₹800.00 on 11 Dec | ₹3,000.00 |

Asha also pays ₹500.00 on 12 Dec. The expected report is **₹3,000.00** and exactly the INV-01 row above. The two eligible payments total ₹2,000.00. An invoice due on 12 Dec and an invoice due on 30 Nov are both outside the report period.

## Missed classes this week

Count each class on which the student has an explicit absent mark in the reporting period. Two different classes on one day count separately. An unrecorded mark is unknown. If coverage is incomplete, say so and describe results as recorded absences. If coverage is unavailable, explain why the question cannot be answered.

### Hand calculation

| Student | Recorded absences in the demo week | Count | More than three? |
|---|---|---:|---|
| Dev | 7, 8 and 9 Dec | 3 | No |
| Mira | Two on 7 Dec, one on 8 Dec and one on 11 Dec | 4 | Yes |

The expected result for “Who missed more than three classes this week?” is one row, **Mira · 4**, for 7–11 December. “At least three” includes both students.

## Ambiguous questions

Ask one focused clarification when the intended report, period or student is unclear. For “How much are the fees?”, ask “Do you mean fees billed, payments received, or fees still pending?” For “Fees kitni hain?”, ask “Aap billed fees, received payments ya pending fees pooch rahe hain?” Resolve ambiguous student names within the signed-in institute. Explain when a requested metric is unavailable. Report zero only when the report has adequate data and computes zero.

## Phase test record

- Fee fixture reviewed against the due-date and payment cutoffs. Expected total and single supporting row match the definition.
- Attendance fixture reviewed against the date range and both comparison operators. The strict comparison returns only Mira.
- Local Python assertions passed for the fixture arithmetic, date boundaries and both absence thresholds. The smoke script passed a syntax check.
- On 11 December 2026, the initial live smoke test reached Gemini 3.1 Flash-Lite and repeatedly received HTTP 503 `UNAVAILABLE`. Google reported high demand for the model.
- On 12 December 2026, Gemini 3.5 Flash-Lite passed the live smoke check with `pending_fees`, `this_month` and `hinglish`. The provider reported 105 input and 23 output tokens.
