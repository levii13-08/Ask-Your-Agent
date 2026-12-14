import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from seed import TABLES, build_databases


DEMO_DATE = "2026-12-11"


def snapshot(paths):
    result = {}
    for path in paths:
        with closing(sqlite3.connect(path)) as db:
            result[path.name] = {
                table: db.execute(f"SELECT * FROM {table} ORDER BY 1, 2").fetchall()
                for table in TABLES
            }
    return result


def pending_rows(db):
    return db.execute(
        """
        SELECT i.id, s.name, i.due_on, i.amount_paise,
               COALESCE(SUM(p.amount_paise), 0) AS paid,
               i.amount_paise - COALESCE(SUM(p.amount_paise), 0) AS balance
        FROM fee_invoices AS i
        JOIN students AS s ON s.id = i.student_id
        LEFT JOIN payments AS p ON p.invoice_id = i.id AND p.posted_on <= ?
        WHERE i.due_on BETWEEN ? AND ?
        GROUP BY i.id
        HAVING balance > 0
        ORDER BY i.id
        """,
        (DEMO_DATE, "2026-12-01", DEMO_DATE),
    ).fetchall()


def absence_counts(db):
    return db.execute(
        """
        SELECT s.name, COUNT(*)
        FROM attendance AS a
        JOIN students AS s ON s.id = a.student_id
        JOIN classes AS c ON c.id = a.class_id
        WHERE a.status = 'absent' AND c.held_on BETWEEN ? AND ?
        GROUP BY s.id
        ORDER BY s.name
        """,
        ("2026-12-07", DEMO_DATE),
    ).fetchall()


class SeedTests(unittest.TestCase):
    def setUp(self):
        workspace = TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.output_dir = Path(workspace.name)
        self.paths = build_databases(self.output_dir)

    def test_rebuild_has_identical_rows_counts_and_totals(self):
        first = snapshot(self.paths)
        self.assertEqual(first, snapshot(build_databases(self.output_dir)))
        for path, expected in zip(
            self.paths,
            [
                ((1, 2, 4, 4, 7, 10, 27), 1_110_000, 560_000),
                ((1, 2, 4, 5, 4, 10, 27), 995_000, 300_000),
            ],
        ):
            with self.subTest(institute=path.stem):
                counts, billed, paid = expected
                rows = first[path.name]
                self.assertEqual(tuple(len(rows[table]) for table in TABLES), counts)
                self.assertEqual(sum(row[3] for row in rows["fee_invoices"]), billed)
                self.assertEqual(sum(row[3] for row in rows["payments"]), paid)
        a, b = (first[path.name]["students"][0] for path in self.paths)
        self.assertEqual(a[0], b[0])
        self.assertNotEqual(a[1], b[1])

    def test_foreign_keys_and_unique_student_class_marks(self):
        for path in self.paths:
            with self.subTest(institute=path.stem), closing(sqlite3.connect(path)) as db:
                db.execute("PRAGMA foreign_keys = ON")
                self.assertEqual(db.execute("PRAGMA integrity_check").fetchone(), ("ok",))
                self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
                with self.assertRaisesRegex(sqlite3.IntegrityError, "FOREIGN KEY"):
                    db.execute("INSERT INTO payments VALUES (99, 'missing', ?, 100)", (DEMO_DATE,))
                with self.assertRaisesRegex(sqlite3.IntegrityError, "FOREIGN KEY"):
                    db.execute("INSERT INTO attendance VALUES (4, 3, 2, 'absent')")
                with self.assertRaisesRegex(sqlite3.IntegrityError, "UNIQUE"):
                    db.execute("INSERT INTO attendance VALUES (1, 3, 1, 'absent')")

    def test_pending_examples_and_collections_use_date_cutoffs(self):
        expected_reports = [
            ([("INV-01", "Asha", DEMO_DATE, 500_000, 200_000, 300_000)], 300_000, 400_000),
            (
                [
                    ("INV-01", "Isha", "2026-12-03", 400_000, 150_000, 250_000),
                    ("INV-02", "Kabir", "2026-12-10", 180_000, 0, 180_000),
                ],
                430_000,
                250_000,
            ),
        ]
        for path, (expected_rows, expected_balance, expected_collections) in zip(
            self.paths, expected_reports
        ):
            with self.subTest(institute=path.stem), closing(sqlite3.connect(path)) as db:
                rows = pending_rows(db)
                self.assertEqual(rows, expected_rows)
                self.assertEqual(sum(row[-1] for row in rows), expected_balance)
                collected = db.execute(
                    "SELECT SUM(amount_paise) FROM payments WHERE posted_on BETWEEN ? AND ?",
                    ("2026-12-01", DEMO_DATE),
                ).fetchone()[0]
                self.assertEqual(collected, expected_collections)

    def test_attendance_examples_exclude_unrecorded_and_out_of_period_marks(self):
        for path, name, missing_class, expected in zip(
            self.paths,
            ("Dev", "Kabir"),
            (8, 7),
            ([("Dev", 3), ("Mira", 4)], [("Isha", 2), ("Kabir", 3), ("Zoya", 1)]),
        ):
            with self.subTest(institute=path.stem), closing(sqlite3.connect(path)) as db:
                missing = db.execute(
                    """
                    SELECT a.status
                    FROM students AS s
                    JOIN classes AS c ON c.batch_id = s.batch_id
                    LEFT JOIN attendance AS a ON a.student_id = s.id AND a.class_id = c.id
                    WHERE s.name = ? AND c.id = ?
                    """,
                    (name, missing_class),
                ).fetchone()
                self.assertEqual(missing, (None,))
                counts = absence_counts(db)
                self.assertEqual(counts, expected)
                strict = [row for row in counts if row[1] > 3]
                inclusive = [row for row in counts if row[1] >= 3]
                self.assertEqual(strict, [("Mira", 4)] if name == "Dev" else [])
                self.assertEqual(
                    inclusive,
                    [("Dev", 3), ("Mira", 4)] if name == "Dev" else [("Kabir", 3)],
                )


if __name__ == "__main__":
    unittest.main()
