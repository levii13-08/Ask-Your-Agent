"use strict";

const byId = (id) => document.getElementById(id);
const login = byId("login-view");
const workspace = byId("workspace");
const logout = byId("logout");
const sessionStatus = byId("session-status");
const loginForm = byId("login-form");
const loginSubmit = byId("login-submit");
const questionForm = byId("question-form");
const question = byId("question");
const askSubmit = byId("ask-submit");
const questionStatus = byId("question-status");
const result = byId("result");
const answer = byId("answer");
const period = byId("result-period");
const rowCount = byId("result-rows");
const tableWrap = byId("result-table-wrap");
const tableHead = byId("result-table").tHead;
const tableBody = byId("result-table").tBodies[0];
const dictation = setupDictation(
  question, byId("dictation-toggle"), byId("dictation-language"), byId("dictation-status"),
);

const ROW_LIMIT = 10;
const dateFormat = new Intl.DateTimeFormat("en-GB", {
  day: "numeric", month: "short", year: "numeric", timeZone: "UTC",
});
const currencyFormat = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" });
const attendanceCount = new Intl.NumberFormat("en-IN");
const formatDate = (value) => dateFormat.format(new Date(`${value}T00:00:00Z`));
const formatMoney = (paise) => currencyFormat.format(paise / 100);
const columns = {
  pending_fees: [
    ["invoice_id", "Invoice"], ["student", "Student"], ["due_on", "Due date", formatDate],
    ["billed_paise", "Billed (INR)", formatMoney], ["paid_paise", "Paid (INR)", formatMoney],
    ["balance_paise", "Pending (INR)", formatMoney],
  ],
  payments_received: [
    ["payment_id", "Payment"], ["invoice_id", "Invoice"], ["student", "Student"],
    ["posted_on", "Posted date", formatDate], ["amount_paise", "Received (INR)", formatMoney],
  ],
  absences: [
    ["student", "Student"], ["absences", "Recorded absences (classes)", (value) => attendanceCount.format(value)],
  ],
  students: [["student", "Student"], ["batch", "Batch"]],
  batches: [["batch", "Batch"]],
};

let activeQuestion = null;

function post(path, body, signal) {
  return fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
}

function clearResult() {
  result.hidden = true;
  answer.textContent = "";
  answer.removeAttribute("lang");
  period.textContent = "";
  rowCount.textContent = "";
  tableWrap.hidden = true;
  tableHead.replaceChildren();
  tableBody.replaceChildren();
}

function resetQuestion() {
  dictation.cancel();
  activeQuestion?.abort();
  activeQuestion = null;
  questionForm.reset();
  askSubmit.disabled = false;
  questionStatus.textContent = "";
  clearResult();
}

function showLogin(message = "", focus = true) {
  resetQuestion();
  workspace.hidden = true;
  logout.hidden = true;
  byId("institute-name").textContent = "";
  byId("reporting-date").textContent = "";
  byId("reporting-date").removeAttribute("datetime");
  loginForm.reset();
  login.hidden = false;
  sessionStatus.textContent = message;
  if (focus) byId("username").focus();
}

async function restoreSession({ focus = false, failureMessage = "" } = {}) {
  try {
    const response = await fetch("/api/session");
    if (response.status === 401) {
      showLogin(failureMessage, focus);
      return;
    }
    if (!response.ok) throw new Error("Session unavailable");
    const session = await response.json();
    login.hidden = true;
    loginForm.reset();
    byId("institute-name").textContent = session.institute_name;
    byId("reporting-date").dateTime = session.reporting_date;
    byId("reporting-date").textContent = `${formatDate(session.reporting_date)} (IST)`;
    sessionStatus.textContent = "";
    logout.hidden = false;
    workspace.hidden = false;
    if (focus) question.focus();
  } catch {
    showLogin("We couldn't load your institute. Please try signing in again.", focus);
  }
}

function renderResult(data) {
  const headings = columns[data.report];
  const rows = Array.isArray(data.rows) ? data.rows : [];
  const messages = { answer: "Answer", clarification: "Clarification needed", refusal: "Unavailable", error: "Request failed" };
  byId("result-title").textContent = messages[data.kind] || "Answer";
  answer.lang = data.language === "hinglish" ? "hi-Latn" : "en";
  answer.textContent = data.answer;
  if (data.period) {
    const [first, last] = data.period.map(formatDate);
    period.textContent = first === last ? `Period: ${first} (IST)` : `Period: ${first} – ${last} (IST)`;
  }
  if (headings) {
    const visible = rows.slice(0, ROW_LIMIT);
    const noun = rows.length === 1 ? "row" : "rows";
    rowCount.textContent = rows.length > ROW_LIMIT
      ? `Showing ${visible.length} of ${rows.length} rows. The answer covers all matching rows.`
      : `${rows.length} supporting ${noun}`;
    if (visible.length) {
      const header = tableHead.insertRow();
      for (const [key, label] of headings) {
        const cell = document.createElement("th");
        cell.scope = "col";
        cell.textContent = label;
        if (key.endsWith("_paise") || key === "absences") cell.classList.add("number");
        header.append(cell);
      }
      for (const row of visible) {
        const line = tableBody.insertRow();
        for (const [key, , format] of headings) {
          const cell = line.insertCell();
          cell.textContent = format ? format(row[key]) : row[key];
          if (key.endsWith("_paise") || key === "absences") cell.classList.add("number");
        }
      }
      tableWrap.hidden = false;
    }
  }
  result.hidden = false;
}

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  loginSubmit.disabled = true;
  sessionStatus.textContent = "Signing in…";
  try {
    const response = await post("/api/login", {
      username: byId("username").value,
      password: byId("password").value,
    });
    if (response.status === 401) {
      sessionStatus.textContent = "Invalid username or password.";
      byId("password").focus();
    } else if (!response.ok) {
      sessionStatus.textContent = "We couldn't sign you in. Please try again.";
    } else {
      await restoreSession({ focus: true });
    }
  } catch {
    sessionStatus.textContent = "We couldn't reach the server. Please try again.";
  } finally {
    loginSubmit.disabled = false;
  }
});

logout.addEventListener("click", async () => {
  logout.disabled = true;
  resetQuestion();
  workspace.hidden = true;
  sessionStatus.textContent = "Signing out…";
  try {
    const response = await post("/api/logout");
    if (!response.ok) throw new Error("Sign-out failed");
    showLogin("", true);
  } catch {
    sessionStatus.textContent = "We couldn't sign you out. Please try again.";
    logout.focus();
  } finally {
    logout.disabled = false;
  }
});

for (const example of document.querySelectorAll("[data-question]")) {
  example.addEventListener("click", () => {
    dictation.cancel();
    question.value = example.dataset.question;
    question.focus();
  });
}

questionForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (dictation.isActive()) {
    byId("dictation-status").textContent = "Stop the mic and review the transcript before asking.";
    return;
  }
  const text = question.value.trim();
  if (!text) {
    questionStatus.textContent = "Enter a question.";
    question.focus();
    return;
  }
  if (activeQuestion) return;
  dictation.cancel();
  const request = new AbortController();
  activeQuestion = request;
  askSubmit.disabled = true;
  clearResult();
  questionStatus.textContent = "Checking your records…";
  try {
    const response = await post("/api/question", { question: text }, request.signal);
    if (activeQuestion !== request) return;
    if (response.status === 401) {
      showLogin("Your session expired. Please sign in again.");
      return;
    }
    const data = await response.json();
    if (activeQuestion !== request) return;
    if (typeof data.answer !== "string") throw new Error("Unexpected response");
    renderResult(data);
    questionStatus.textContent = "Response ready.";
  } catch {
    if (activeQuestion === request) {
      questionStatus.textContent = "We couldn't load an answer. Please try again.";
    }
  } finally {
    if (activeQuestion === request) {
      askSubmit.disabled = false;
      activeQuestion = null;
    }
  }
});

window.addEventListener("pagehide", () => dictation.cancel());
window.addEventListener("pageshow", (event) => {
  if (event.persisted) {
    resetQuestion();
    workspace.hidden = true;
    logout.hidden = true;
    restoreSession();
  }
});
restoreSession();
