"use strict";

function setupDictation(question, button, language, status) {
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const unavailable = !window.isSecureContext || !Recognition;
  const fallback = unavailable ? "Voice input is unavailable here. You can type your question." : "";
  const debug = new URLSearchParams(window.location.search).get("voiceDebug") === "1";
  const silent = "No speech detected. Try the mic again or type.";
  const empty = "Recognition ended without a transcript. Try the mic again or type.";
  const failed = "Voice recognition failed. Try again or type.";
  const ready = "Transcript ready. Review it, then press Ask question.";
  const errors = {
    "not-allowed": "Microphone permission was denied. Allow it in your browser or type.",
    "service-not-allowed": "Voice recognition is blocked by your browser. You can type.",
    "audio-capture": "Audio capture failed. Check your microphone or type.",
    "no-speech": silent,
    "network": "Voice recognition couldn't connect. Try again or type.",
    "language-not-supported": "This dictation language is unavailable. Switch languages or type.",
  };
  let active = null;

  function trace(eventName, code) {
    if (debug) console.info(`[voice] ${eventName}${code ? ` ${code}` : ""}`);
  }

  function showButton(activeMic) {
    button.setAttribute("aria-pressed", String(activeMic));
    const action = activeMic ? "Stop dictation" : "Start dictation";
    button.setAttribute("aria-label", action);
    button.title = action;
  }

  function show(activeMic, message) {
    showButton(activeMic);
    language.disabled = unavailable || activeMic;
    status.textContent = message;
  }

  function render(capture, interim = "") {
    const words = [capture.finalText, interim].filter(Boolean).join(" ");
    const separator = capture.draft && !/\s$/.test(capture.draft) ? " " : "";
    const text = capture.draft + (words ? separator + words : "");
    question.value = text.slice(0, question.maxLength);
    return text.length > question.maxLength;
  }

  function finish(message, { abort = false, keepEdit = false } = {}) {
    const capture = active;
    active = null;
    if (capture && !keepEdit) {
      const shortened = render(capture);
      if (!message) {
        message = shortened ? "Transcript shortened to fit. Review it before asking."
          : capture.finalText ? ready : empty;
      }
    }
    button.disabled = unavailable;
    show(false, message ?? fallback);
    if (capture) {
      window.clearTimeout(capture.timeout);
      if (abort) {
        try {
          trace("app.abort");
          capture.recognition.abort();
        } catch {
          // The recognizer can already have detached when navigation wins the race.
        }
      }
    }
  }

  function start() {
    let recognition;
    try {
      recognition = new Recognition();
      recognition.lang = language.value;
      recognition.continuous = true;
      recognition.interimResults = true;
      const capture = { recognition, draft: question.value, finalText: "", stopping: false };
      active = capture;
      show(true, "Starting microphone…");

      recognition.onstart = () => {
        trace("start");
        if (active === capture && !capture.stopping) show(true, "Listening…");
      };
      for (const name of ["audiostart", "soundstart", "speechstart"]) {
        recognition[`on${name}`] = () => trace(name);
      }
      recognition.onresult = (event) => {
        trace("result");
        if (active !== capture) return;
        // Each snapshot already contains prior final results and the latest interim results.
        const finals = [];
        const interims = [];
        for (const result of Array.from(event.results)) {
          const words = result[0]?.transcript.trim();
          if (words) (result.isFinal ? finals : interims).push(words);
        }
        capture.finalText = finals.join(" ");
        render(capture, interims.join(" "));
      };
      recognition.onend = () => {
        trace("end");
        if (active === capture) finish();
      };
      recognition.onnomatch = () => {
        trace("nomatch");
        if (active === capture && !capture.stopping) {
          status.textContent = "Speech wasn't recognized. Keep speaking or stop the mic.";
        }
      };
      recognition.onerror = (event) => {
        const code = Object.hasOwn(errors, event.error) || event.error === "aborted"
          ? event.error : "unknown";
        trace("error", code);
        if (active === capture) finish(errors[code] || failed);
      };
      trace("app.start");
      recognition.start();
    } catch (error) {
      const permissionFailure = error.name === "NotAllowedError" || error.name === "SecurityError";
      trace("app.startFailed", permissionFailure ? "not-allowed" : "unknown");
      finish(permissionFailure ? errors["not-allowed"] : failed);
    }
  }

  button.addEventListener("click", () => {
    if (!active) {
      if (!unavailable) start();
      return;
    }
    const capture = active;
    capture.stopping = true;
    button.disabled = true;
    showButton(false);
    status.textContent = "Finishing dictation…";
    window.clearTimeout(capture.timeout);
    capture.timeout = window.setTimeout(() => {
      if (active === capture) {
        finish(capture.finalText ? undefined : "Recognition did not finish. Try again or type.", { abort: true });
      }
    }, 4000);
    try {
      trace("app.stop");
      capture.recognition.stop();
    } catch {
      finish(failed, { abort: true });
    }
  });

  question.addEventListener("input", () => {
    if (active) finish("Dictation stopped. You can keep typing.", { abort: true, keepEdit: true });
  });
  finish();
  return {
    cancel: () => finish(fallback, { abort: true }),
    isActive: () => active !== null,
  };
}
