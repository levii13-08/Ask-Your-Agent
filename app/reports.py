"""Execute reviewed queries on the database chosen by the server."""

import sqlite3
from contextlib import contextmanager
from datetime import date
from pathlib import Path


DEMO_DATE = date(2026, 12, 11)
DEMO_DATA_START = date(2026, 11, 28)
PENDING_FEES_SQL = """
    WITH invoice_totals AS (
        SELECT i.id AS invoice_id, s.name AS student, i.due_on,
               i.amount_paise AS billed_paise,
               COALESCE(SUM(p.amount_paise), 0) AS paid_paise
        FROM fee_invoices AS i
        JOIN students AS s ON s.id = i.student_id
        LEFT JOIN payments AS p ON p.invoice_id = i.id AND p.posted_on <= ?
        WHERE i.due_on BETWEEN ? AND ?
          AND (? IS NULL OR s.id = ?)
          AND (? IS NULL OR s.batch_id = ?)
        GROUP BY i.id
    )
    SELECT *, billed_paise - paid_paise AS balance_paise
    FROM invoice_totals
    WHERE billed_paise > paid_paise
    ORDER BY due_on, invoice_id
"""
PAYMENTS_RECEIVED_SQL = """
    SELECT p.id AS payment_id, p.invoice_id, s.name AS student,
           p.posted_on, p.amount_paise
    FROM payments AS p
    JOIN fee_invoices AS i ON i.id = p.invoice_id
    JOIN students AS s ON s.id = i.student_id
    WHERE p.posted_on BETWEEN ? AND ?
      AND (? IS NULL OR s.id = ?)
      AND (? IS NULL OR s.batch_id = ?)
    ORDER BY p.posted_on, p.id
"""
STUDENTS_SQL = """
    SELECT s.name AS student, b.name AS batch
    FROM students AS s JOIN batches AS b ON b.id = s.batch_id
    WHERE (? IS NULL OR s.id = ?) AND (? IS NULL OR b.id = ?)
    ORDER BY s.name, s.id
"""
BATCHES_SQL = """
    SELECT name AS batch FROM batches
    WHERE (? IS NULL OR id = ?)
    ORDER BY name, id
"""
ATTENDANCE_SQL = """
    SELECT s.name AS student, COUNT(*) AS expected_marks,
           COUNT(a.status) AS recorded_marks,
           COUNT(CASE WHEN a.status = 'absent' THEN 1 END) AS absences
    FROM students AS s
    JOIN classes AS c ON c.batch_id = s.batch_id AND c.held_on BETWEEN ? AND ?
    LEFT JOIN attendance AS a ON a.student_id = s.id AND a.class_id = c.id
    WHERE (? IS NULL OR s.id = ?) AND (? IS NULL OR s.batch_id = ?)
    GROUP BY s.id
    ORDER BY s.name, s.id
"""


class ReportNotice(Exception):
    def __init__(self, kind: str, reason: str):
        super().__init__(reason)
        self.kind = kind
        self.reason = reason


@contextmanager
def read_only_connection(path: Path):
    db = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
    try:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA query_only = ON")
        yield db
    finally:
        db.close()


def institute_name(db: sqlite3.Connection) -> str:
    return db.execute("SELECT name FROM institute").fetchone()["name"]


def resolve_filters(db, student: str | None, batch: str | None) -> tuple[int | None, int | None]:
    batch_id = None
    if batch is not None:
        row = db.execute("SELECT id FROM batches WHERE name = ? COLLATE NOCASE", (batch,)).fetchone()
        if row is None:
            raise ReportNotice("clarification", "batch_not_found")
        batch_id = row["id"]
    if student is None:
        return None, batch_id

    matches = db.execute(
        """
        SELECT id FROM students
        WHERE (name = ? COLLATE NOCASE OR instr(lower(name), lower(?) || ' ') = 1)
          AND (? IS NULL OR batch_id = ?)
        """,
        (student, student, batch_id, batch_id),
    ).fetchall()
    if not matches:
        raise ReportNotice("clarification", "student_not_found")
    if len(matches) > 1:
        raise ReportNotice("clarification", "student_ambiguous")
    return matches[0]["id"], batch_id


def pending_fees(
    db: sqlite3.Connection, start: date, through: date,
    student_id: int | None = None, batch_id: int | None = None,
) -> dict:
    period = [start.isoformat(), through.isoformat()]
    parameters = (period[1], *period, student_id, student_id, batch_id, batch_id)
    rows = [dict(row) for row in db.execute(PENDING_FEES_SQL, parameters)]
    return {
        "kind": "answer",
        "report": "pending_fees",
        "period": period,
        "total_paise": sum(row["balance_paise"] for row in rows),
        "rows": rows,
    }


def payments_received(
    db: sqlite3.Connection, start: date, through: date,
    student_id: int | None = None, batch_id: int | None = None,
) -> dict:
    period = [start.isoformat(), through.isoformat()]
    parameters = (*period, student_id, student_id, batch_id, batch_id)
    rows = [dict(row) for row in db.execute(PAYMENTS_RECEIVED_SQL, parameters)]
    return {
        "kind": "answer",
        "report": "payments_received",
        "period": period,
        "total_paise": sum(row["amount_paise"] for row in rows),
        "rows": rows,
    }


def students(db: sqlite3.Connection, student_id: int | None, batch_id: int | None) -> dict:
    rows = db.execute(STUDENTS_SQL, (student_id, student_id, batch_id, batch_id))
    return {"kind": "answer", "report": "students", "rows": [dict(row) for row in rows]}


def batches(db: sqlite3.Connection, batch_id: int | None) -> dict:
    rows = db.execute(BATCHES_SQL, (batch_id, batch_id))
    return {"kind": "answer", "report": "batches", "rows": [dict(row) for row in rows]}


def absences(
    db: sqlite3.Connection, start: date, through: date,
    student_id: int | None, batch_id: int | None,
    comparison_operator: str, threshold: int,
) -> dict:
    from operator import eq, ge, gt, le, lt

    comparisons = {">": gt, ">=": ge, "=": eq, "<": lt, "<=": le}
    compare = comparisons[comparison_operator]
    period = [start.isoformat(), through.isoformat()]
    parameters = (*period, student_id, student_id, batch_id, batch_id)
    coverage_rows = db.execute(ATTENDANCE_SQL, parameters).fetchall()
    expected = sum(row["expected_marks"] for row in coverage_rows)
    recorded = sum(row["recorded_marks"] for row in coverage_rows)
    if recorded == 0:
        raise ReportNotice("refusal", "attendance_unavailable")

    rows = [
        {"student": row["student"], "absences": row["absences"]}
        for row in coverage_rows
        if row["recorded_marks"] > 0
        and compare(row["absences"], threshold)
    ]
    return {
        "kind": "answer", "report": "absences", "period": period,
        "comparison_operator": comparison_operator, "threshold": threshold,
        "coverage": "complete" if recorded == expected else "incomplete",
        "rows": rows,
    }
