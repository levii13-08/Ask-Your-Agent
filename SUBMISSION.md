# Submission checklist for 4ARKS AI-D

## Source package

Publish the contents of the source ZIP to a GitHub repository with `README.md` at its root. It includes the app, seed script and schema, tests, reports and the measured evaluation runs. Use repository access that allows the reviewer to open it, such as a private repository shared with the reviewer. The assignment brief and working `.env` belong outside the repository. The package includes `.env.example` with blank secret fields. The reviewer generates both mock databases using the README.

## Final checks completed

The packaged app was extracted into a new directory and installed using the README. Dependency checks passed, both databases seeded, and the default suite passed 22 tests with 8 opt-in tests skipped. The suite verified read-only connections and rejected writes. In fresh Chrome, the live app returned **₹3,000 for Maple** and **₹4,300 for Cedar** in both languages. Cross-institute and missing-exam-data refusals passed. Both database files stayed byte-for-byte unchanged.

An injected Hindi transcript passed the optional voice check in Chrome. It required an explicit **Ask question** click and matched Maple's typed result. The physical microphone and actual browser transcription remain pending. The final source archive was checked for credentials, local configuration, generated data and missing documentation targets. The frozen text cases and scored runtime files match the retained **30/30** result. [Evaluation](EVALUATION.md) · [Voice checks](VOICE_TESTS.md)

The 14 December update adds live interim dictation. Its Chrome regression and simulated-transcript checks passed. Physical-microphone verification remains pending. [Latest voice results](VOICE_TESTS.md)

## Record and share

1. Record the **3–5 minute** screen walkthrough using [DEMO.md](DEMO.md). Cover both institutes, English and Hinglish, an unavailable-data answer, the read-only flow, and measured accuracy and cost.
2. Play your saved video back. Check the audio and whether the invoice rows, totals, and evaluation score are readable. Verify no credentials are visible.
3. Upload it to Loom or Google Drive and set access to **Anyone with the link**. Open the link in an incognito window and make sure the recording plays. If your repo is private, confirm that the invited reviewer can access it with the intended account. A live app link is optional. If you include one, verify it and provide only synthetic demo logins through the appropriate sharing channel.

Real-microphone verification is pending. The typed walkthrough is complete on its own. If you choose to include voice, run the [physical microphone checks](VOICE_TESTS.md) first. The local URL in the README is for running the app on your own machine.

## Submit

Use the **Task Submission Form** linked in the assignment email. Select **AI-D** and enter the GitHub repository link and the walkthrough link. Add the live demo link if you have one. The evaluation report and setup instructions are linked from the repository.

Submit by **Wednesday, 16 December 2026 at 11:59 PM IST**. Save the submission confirmation. If the form fails, reply to the task email with the same links using the subject **Task Submission – AI-D – Your Name**. If you correct a submission, use **Updated submission** in the form notes.
