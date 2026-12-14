"""Run a validated report choice and format its result for the API."""

from pathlib import Path

from app import reports
from app.planner import Language, Plan


MESSAGES = {
    "fee_metric_unspecified": (
        "Do you mean fees billed, payments received, or fees still pending?",
        "Aap billed fees, received payments ya pending fees pooch rahe hain?",
    ),
    "period_unspecified": (
        "What dates should this report cover?",
        "Report kis date range ke liye chahiye?",
    ),
    "student_unspecified": (
        "Which student do you mean? Please give a name.",
        "Aap kis student ki baat kar rahe hain? Naam batayein.",
    ),
    "student_not_found": (
        "I couldn't find that student in your institute. Can you confirm the name or batch?",
        "Aapke institute mein us naam ka student nahi mila. Naam ya batch confirm karein.",
    ),
    "student_ambiguous": (
        "Multiple students match that name. Can you give the full name or batch?",
        "Is naam se kai students match karte hain. Poora naam ya batch batayein.",
    ),
    "batch_not_found": (
        "I couldn't find that batch in your institute. Can you confirm its name?",
        "Aapke institute mein woh batch nahi mila. Batch ka naam confirm karein.",
    ),
    "exam_data_unavailable": (
        "I can't answer because the CRM has no exam scores.",
        "CRM mein exam marks ka data nahi hai, isliye iska jawab nahi de sakta.",
    ),
    "attendance_unavailable": (
        "There are no recorded attendance marks for those dates and filters.",
        "In dates aur filters ke liye attendance marks record nahi hue hain.",
    ),
    "period_outside_demo": (
        "The requested dates fall outside the demo reporting window.",
        "Yeh dates demo reporting window ke bahar hain.",
    ),
    "other_institute": (
        "Reports are limited to the institute in your current session.",
        "Reports sirf us institute ke liye hain jisme aap signed in hain.",
    ),
    "read_only": (
        "This assistant can view CRM reports only. It cannot change records.",
        "Yeh assistant sirf CRM reports dikha sakta hai. Records badal nahi sakta.",
    ),
    "unsupported": (
        "The available CRM reports cover fees, payments, students, batches and absences.",
        "CRM mein fees, payments, students, batches aur absences ki reports available hain.",
    ),
    "provider_timeout": (
        "Gemini did not respond in time. Please try again.",
        "Gemini ne samay par jawab nahi diya. Dobara try karein.",
    ),
    "provider_quota": (
        "Gemini's request quota was reached. Please try again when quota is available.",
        "Gemini ki request quota limit poori ho gayi hai. Quota milne par dobara try karein.",
    ),
    "provider_unavailable": (
        "Gemini is unavailable. Check the model configuration or try again.",
        "Gemini abhi available nahi hai. Model settings check karein ya dobara try karein.",
    ),
    "invalid_model_output": (
        "I couldn't validate the report request. Please rephrase the question.",
        "Report request validate nahi ho payi. Sawaal dobara likhein.",
    ),
    "report_unavailable": (
        "The report database is unavailable. Please try again.",
        "Report database abhi available nahi hai. Dobara try karein.",
    ),
}


def notice(kind: str, reason: str, language: Language, usage=None, period=None) -> dict:
    result = {"kind": kind, "reason": reason, "language": language, "usage": usage, "rows": []}
    result["answer"] = MESSAGES[reason][language == "hinglish"]
    if period is not None:
        result["period"] = [day.isoformat() for day in period]
    return result


def format_summary(result: dict, language: Language) -> str:
    report = result["report"]
    count = len(result["rows"])
    period = " to ".join(result.get("period", ()))
    if report in ("pending_fees", "payments_received"):
        rupees, paise = divmod(result["total_paise"], 100)
        amount = f"₹{rupees:,}.{paise:02d}"
        if report == "pending_fees":
            sentences = (
                f"Pending fees for invoices due from {period} total {amount}.",
                f"{period} ki due invoices mein {amount} fees baaki hai.",
            )
        else:
            sentences = (
                f"Fee payments posted from {period} total {amount}.",
                f"{period} mein {amount} fees receive hui.",
            )
    elif report == "absences":
        sentences = (
            f"Students matching the recorded absence filter from {period}: {count}.",
            f"{period} mein recorded absence filter se match hue students: {count}.",
        )
        if result["coverage"] == "incomplete":
            sentences = (
                sentences[0] + " Some attendance marks are missing, so actual absence counts may differ.",
                sentences[1] + " Kuch attendance marks missing hain, isliye actual counts alag ho sakte hain.",
            )
    elif report == "students":
        sentences = (f"Matching students: {count}.", f"Match hue students: {count}.")
    else:
        sentences = (f"Matching batches: {count}.", f"Match hue batches: {count}.")
    return sentences[language == "hinglish"]


def answer_question(plan: Plan, path: Path) -> dict:
    decision = plan.decision
    language = decision.language
    if decision.kind != "answer":
        return notice(decision.kind, decision.reason, language, plan.usage)

    period = decision.dates(reports.DEMO_DATE)
    if period and (period[0] < reports.DEMO_DATA_START or period[1] > reports.DEMO_DATE):
        return notice("refusal", "period_outside_demo", language, plan.usage, period)

    try:
        with reports.read_only_connection(path) as db:
            student, batch = reports.resolve_filters(db, decision.student, decision.batch)
            match decision.report:
                case "pending_fees":
                    result = reports.pending_fees(db, *period, student, batch)
                case "payments_received":
                    result = reports.payments_received(db, *period, student, batch)
                case "students":
                    result = reports.students(db, student, batch)
                case "batches":
                    result = reports.batches(db, batch)
                case "absences":
                    result = reports.absences(
                        db, *period, student, batch, decision.comparison_operator, decision.threshold
                    )
    except reports.ReportNotice as error:
        return notice(error.kind, error.reason, language, plan.usage, period)
    return {
        **result, "language": language, "usage": plan.usage, "answer": format_summary(result, language)
    }
