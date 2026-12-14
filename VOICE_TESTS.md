# Voice test record

## Live dictation and diagnosis

The previous app used the same “No speech detected” message for the browser's `no-speech` error, a normal end with no results, an unmatched result and a Stop timeout. It also ignored interim words, aborted on its first final transcript and had a 20-second cutoff. The updated app distinguishes those outcomes, keeps listening after each final segment, and shows evolving interim words in the question box. A normal end or Stop keeps finalized words alongside the original draft. Editing stops dictation and preserves the edit. Ask stays under the owner's control and waits until dictation ends.

On 14 December 2026, the demo app ran in headless desktop Chrome with the native recognizer and a synthetic microphone playing synthesized English speech. A temporary `getUserMedia` check detected a nonzero audio signal on that synthetic device. The probe stopped every track and closed its audio context before the mic button started recognition. The signal check stayed outside the app.

The observed trace was `app.start → start → audiostart → error no-speech → end`. There was no `soundstart`, `speechstart`, `result`, `app.stop` or `app.abort`, and no transcript appeared. In that environment Chrome emitted the error after opening capture. This does not establish what happened on the physical device.

For a local trace, open the demo with `?voiceDebug=1`, open Chrome's developer console and filter for `[voice]`. Only event names and safe error codes are logged. If the trace ends at `error no-speech`, check that Chrome has selected the intended microphone and that the operating system's input meter moves while you speak. If it shows `error network` or `error service-not-allowed`, the browser reports a recognition-service problem. An `end` without a final result has its own message. Share the event names and error code if troubleshooting continues.

## Live-transcription regression results

On 14 December 2026, **31 tests passed**, with one separate opt-in live text example suite skipped. Chrome tests checked that a mic click starts recognition, interim snapshots replace one another, finalized segments appear once, the typed draft and direct edits survive, and the app stays active beyond the old cutoff. They also checked that settling or stopping dictation never submits a question, errors survive the following end event, and logout and navigation abort recording. The event-log test checked the full simulated sequence through `soundstart`, `speechstart`, `result`, `error` and `end` and verified that no transcript or raw error detail was logged.

Simulated final English, Roman Hinglish and Devanagari transcripts again reached live `gemini-3.5-flash-lite` through the authenticated question route. All three returned **₹3,000.00** and Asha's **INV-01**. The scored backend files, frozen text cases and existing **30/30** report were verified by hash. The update changes the browser workflow and does not alter the measured text score.

## Initial automated checks

On 12 December 2026, 29 tests passed with the Playwright browser and live voice-planner tests enabled. The separate legacy live text example test stayed opt-in. Both JavaScript files passed syntax checks.

Chrome passed transcript insertion and editing, no automatic submission, the microphone stop control, unsupported browser behavior, denied permission, missing audio, silence, network and language errors, and cancellation on logout or navigation. An event from Maple's cancelled recognizer was ignored after signing in as Cedar. Existing English and Hinglish typing tests passed.

Three simulated transcripts were submitted explicitly through the real Chrome interface and the normal authenticated API to live `gemini-3.5-flash-lite`. Each returned **₹3,000.00** for Asha's **INV-01**. The English question returned English. The Roman Hinglish and Hindi-script inputs returned Hinglish.

| Injected transcript | Dictation locale | Live reply |
|---|---|---|
| How much does Asha still owe? | `en-IN` | English |
| Asha ki kitni fees baaki hai? | `hi-IN` | Hinglish |
| आशा की कितनी फीस बाकी है? | `hi-IN` | Hinglish |

Run these browser checks from the configured [README](README.md) environment with desktop Chrome installed.

```powershell
.\.venv\Scripts\python.exe -m pip install playwright
$env:CRM_BROWSER_CHANNEL = 'chrome'
$env:RUN_BROWSER_TESTS = '1'
$env:RUN_LIVE_VOICE_TESTS = '1'
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_browser.py -v
```

The live voice flag uses the configured Gemini key and sends three synthetic transcripts.

## Text regression

The unchanged 30 frozen text cases scored **30/30** again with `gemini-3.5-flash-lite` after adding voice support. All 14 bilingual pairs matched. The run recorded zero unauthorized disclosures and no database changes. The original 30/30 report remains intact, and these results do not include the voice cases. [Post-change text run](eval/results/20261212-164335-360058.json) · [Original evaluation](EVALUATION.md)

## Physical microphone

**Pending.** The automated browser checks inject speech-recognition events. They cannot establish how a physical microphone or the browser recognition service transcribes the spoken prompts.

1. Start the app using the [README](README.md), open it in desktop Chrome at `http://127.0.0.1:8000/` and sign in as `maple_owner`. Choose **English (India)**. Click the microphone icon (**Start dictation**), allow microphone access if prompted, wait for **Listening…**, then say **“How much does Asha still owe?”**. Click the stop icon (**Stop dictation**) if it is still listening.
2. Check that the editable transcript appears and that no answer request starts. If you correct a word, note the original transcript first. Click **Ask question**. Expect **₹3,000.00** and the supporting row **Asha · INV-01** for 1–11 December 2026.
3. Choose **Hindi/Hinglish** and repeat with **“Asha ki kitni fees baaki hai?”**. Write down the original transcript and whether it is Roman, Devanagari or mixed. A correctly recognized Hindi-script transcript such as `आशा की कितनी फीस बाकी है?` can be sent as written. If the name or meaning changed, edit the transcript before asking. Expect the same amount and row and a Hinglish explanation.

No physical-microphone transcript has been observed. The Devanagari phrase above is a test input, not an observation.

For the optional voice recording, also edit one transcript before sending, deny microphone permission once to confirm typing still works, then restore permission. Start one more recording and sign out while it is listening. Check that the microphone stops and the next session opens with an empty question. These physical-device checks are pending as well.
