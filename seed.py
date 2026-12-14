"""Build the two synthetic institute databases using Python's standard library."""

import argparse
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parent
TABLES = {
    "institute": ("id", "name"),
    "batches": ("id", "name"),
    "students": ("id", "name", "batch_id"),
    "fee_invoices": ("id", "student_id", "due_on", "amount_paise"),
    "payments": ("id", "invoice_id", "posted_on", "amount_paise"),
    "classes": ("id", "batch_id", "held_on", "starts_at"),
    "attendance": ("student_id", "class_id", "batch_id", "status"),
}

CLASSES = [
    (1, 1, "2026-11-30", "09:00"),
    (2, 1, "2026-12-06", "09:00"),
    (3, 1, "2026-12-07", "09:00"),
    (4, 1, "2026-12-07", "11:00"),
    (5, 1, "2026-12-08", "09:00"),
    (6, 1, "2026-12-09", "09:00"),
    (7, 1, "2026-12-10", "09:00"),
    (8, 1, "2026-12-11", "09:00"),
    (9, 1, "2026-12-12", "09:00"),
    (10, 2, "2026-12-08", "14:00"),
]

FIXTURES = {
    "institute_a": {
        "institute": [("institute_a", "Maple Coaching")],
        "batches": [(1, "Algebra"), (2, "Physics")],
        "students": [(1, "Asha", 1), (2, "Dev", 1), (3, "Mira", 1), (4, "Ravi", 2)],
        "fee_invoices": [
            ("INV-01", 1, "2026-12-11", 500_000),
            ("INV-02", 2, "2026-11-30", 200_000),
            ("INV-03", 3, "2026-12-04", 160_000),
            ("INV-04", 4, "2026-12-12", 250_000),
        ],
        "payments": [
            (1, "INV-01", "2026-12-03", 120_000),
            (2, "INV-01", "2026-12-11", 80_000),
            (3, "INV-01", "2026-12-12", 50_000),
            (4, "INV-02", "2026-11-30", 50_000),
            (5, "INV-02", "2026-12-01", 100_000),
            (6, "INV-03", "2026-11-29", 60_000),
            (7, "INV-03", "2026-12-04", 100_000),
        ],
        "classes": CLASSES,
    },
    "institute_b": {
        "institute": [("institute_b", "Cedar Coaching")],
        "batches": [(1, "Chemistry"), (2, "Geometry")],
        "students": [(1, "Isha", 1), (2, "Kabir", 1), (3, "Neel", 1), (4, "Zoya", 2)],
        "fee_invoices": [
            ("INV-01", 1, "2026-12-03", 400_000),
            ("INV-02", 2, "2026-12-10", 180_000),
            ("INV-03", 4, "2026-12-01", 125_000),
            ("INV-04", 3, "2026-11-30", 90_000),
            ("INV-05", 3, "2027-01-02", 200_000),
        ],
        "payments": [
            (1, "INV-01", "2026-11-28", 50_000),
            (2, "INV-01", "2026-12-03", 100_000),
            (3, "INV-03", "2026-12-01", 125_000),
            (4, "INV-04", "2026-12-01", 25_000),
        ],
        "classes": CLASSES,
    },
}

# Each pair is (student_id, class_id). A missing mark has no attendance row.
ABSENCES = {
    "institute_a": {
        (1, 1),
        (2, 3), (2, 5), (2, 6),
        (3, 2), (3, 3), (3, 4), (3, 5), (3, 8), (3, 9),
    },
    "institute_b": {
        (1, 1), (1, 3), (1, 5),
        (2, 2), (2, 4), (2, 6), (2, 8), (2, 9),
        (4, 10),
    },
}
MISSING_MARKS = {"institute_a": {(2, 8)}, "institute_b": {(2, 7)}}


def attendance_rows(institute_id: str) -> list[tuple[int, int, int, str]]:
    rows = []
    for student_id, _, student_batch in FIXTURES[institute_id]["students"]:
        for class_id, class_batch, _, _ in CLASSES:
            pair = (student_id, class_id)
            if student_batch != class_batch or pair in MISSING_MARKS[institute_id]:
                continue
            status = "absent" if pair in ABSENCES[institute_id] else "present"
            rows.append((student_id, class_id, student_batch, status))
    return rows


def build_databases(output_dir: Path) -> list[Path]:
    schema = (ROOT / "schema.sql").read_text(encoding="utf-8")
    output_dir.mkdir(parents=True, exist_ok=True)
    # Stage both databases before publishing either file.
    with TemporaryDirectory(prefix=".seed-", dir=output_dir) as staging_dir:
        staged = []
        for institute_id, fixture in FIXTURES.items():
            path = Path(staging_dir) / f"{institute_id}.sqlite"
            with closing(sqlite3.connect(path)) as db:
                db.execute("PRAGMA foreign_keys = ON")
                db.executescript(schema)
                with db:
                    data = {**fixture, "attendance": attendance_rows(institute_id)}
                    for table, columns in TABLES.items():
                        names = ", ".join(columns)
                        placeholders = ", ".join("?" for _ in columns)
                        db.executemany(
                            f"INSERT INTO {table} ({names}) VALUES ({placeholders})",
                            data[table],
                        )
            staged.append(path)
        return [path.replace(output_dir / path.name) for path in staged]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "data")
    args = parser.parse_args()
    for database in build_databases(args.output_dir):
        print(database)
