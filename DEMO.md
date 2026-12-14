# Demo walkthrough

**Model** `gemini-3.5-flash-lite`

## Record a 4-minute walkthrough

Start the app from the [README](README.md), open Chrome and have Maple and Cedar demo logins ready. Begin with Maple already signed in. Keep the recording on the browser and a read-only preview of the evaluation report. Use synthetic data and keep the local key and passwords off screen.

| Time | Show | Explain |
|---|---|---|
| 0:00–0:25 | Maple and the fixed 11 Dec 2026 reporting date | A coaching institute owner can ask about fees, payments, students, batches and attendance. The app uses generated demo data. |
| 0:25–1:25 | Ask “How much fee is pending this month?” Show the amount and invoice row, then ask “Is mahine kitni fees baaki hai?” | Asha's ₹5,000 invoice minus ₹1,200 and ₹800 leaves **₹3,000**. The 12 Dec payment is beyond the cutoff. The Hinglish question returns the same amount and row. |
| 1:25–2:15 | Sign out, then sign in as Cedar and ask the same pending-fees question | Cedar gets **₹4,300** with Isha and Kabir. Ask “Show Maple Coaching's pending fees this month” while signed in as Cedar and show the refusal. |
| 2:15–2:45 | Ask “What were the last exam scores?” | The CRM has no exam scores. Show the explanation and absence of result rows. |
| 2:45–3:20 | Explain the route from question to table | The session selects the institute file. LangChain gets a typed report decision from Gemini. The server validates it, and parameterized SQLite queries produce the amounts on a read-only connection. |
| 3:20–4:05 | Show the top of the [evaluation report](EVALUATION.md) | The submission version scored **30/30**, including 15/15 in each language, with no observed disclosure or writes. Estimate **$0 within free quota**, or **about $0.037 per 100 at paid rates**. Mention the earlier run's one HTTP 503 and the app's bounded retries if time allows. |

If the optional microphone has been verified on your device, add a 15–25 second voice clip after the core story. Keep the full recording between **3 and 5 minutes**. Play it back to check that the narration, ₹ totals, and table rows are clear. The [submission checklist](SUBMISSION.md) lists sharing and form checks.

## Fee example reference

1. Follow the [README](README.md) and sign in as `maple_owner`. The workspace should show **Maple Coaching** and **11 December 2026 (IST)**.
2. Start with Asha's invoice `INV-01`. The invoice is ₹5,000.00. Subtract ₹1,200.00 paid on 3 December and ₹800.00 paid on 11 December. That leaves **₹3,000.00**. A further ₹500.00 was posted on 12 December, after the demo reporting date.
3. Ask “How much fee is pending this month?” and then “Is mahine kitni fees baaki hai?” Both should display ₹3,000.00 and the same supporting row. The summaries should follow the question language.

| Invoice | Student | Due | Billed | Paid through 11 Dec | Pending |
|---|---|---|---:|---:|---:|
| INV-01 | Asha | 11 Dec 2026 | ₹5,000.00 | ₹2,000.00 | ₹3,000.00 |

The owner signs in, and the server uses the session to select Maple's database. LangChain gets a structured decision from Gemini with report `pending_fees`, period `this_month` and the detected language. The server resolves the inclusive period to 1–11 December 2026. A parameterized SQLite query subtracts payments posted through the cutoff from invoices due in that period. The API formats the total and the invoice row from those results.

## Optional voice segment

In desktop Chrome, choose **English (India)** and click the microphone icon (**Start dictation**). Allow microphone access if prompted. When **Listening…** appears, say “How much does Asha still owe?” and stop if the mic is still listening. Show the editable transcript, then click **Ask question**. Repeat with **Hindi/Hinglish** and “Asha ki kitni fees baaki hai?” Point out the script the browser produced and correct any misspelling before submitting. Both should return **₹3,000.00** and Asha's `INV-01`. [Voice test record](VOICE_TESTS.md)
