# Phase 2 datasets and verification

Run `python seed.py` to generate or rebuild the two synthetic SQLite fixtures in `data/`. Use `--output-dir` to build either copy of the fixture set in another directory. Run `python -m unittest discover -s tests -v` to verify the seed. The tests generate their own temporary databases.

| Fixture | Students | Batches | Invoices | Payments | Classes | Recorded marks | Pending fees through 11 Dec | December receipts through 11 Dec |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Maple Coaching | 4 | 2 | 4 | 7 | 10 | 27 | ₹3,000.00 | ₹4,000.00 |
| Cedar Coaching | 4 | 2 | 5 | 4 | 10 | 27 | ₹4,300.00 | ₹2,500.00 |

Both fixtures reuse local IDs, including student 1 and invoice INV-01. Invoices include outstanding, fully paid and unpaid examples. Payments include allocations before the invoice's due month and after the demo cutoff. Classes include the Sunday before the demo week, two sessions on Monday, and the Saturday after the cutoff. Every student belongs to a single batch for the demo. Each scheduled class in that batch expects one mark. An omitted mark represents incomplete attendance coverage.

## Test results

- Both datasets rebuilt with identical rows, counts, monetary totals and SHA-256 checksums.
- SQLite integrity and foreign-key checks passed for both files. The schema rejected a payment for an unknown invoice, an attendance mark for a different batch and a second mark for the same student and class.
- Maple's pending report returned only Asha's INV-01 with ₹3,000.00 outstanding. Cedar's report returned Isha and Kabir with ₹4,300.00 outstanding.
- The strict attendance threshold returned only Mira with four Maple absences. The inclusive threshold also returned Dev with three. Dev and Cedar's Kabir each have one unrecorded mark and each still has exactly three recorded absences in the demo week.
- The frozen suite has 30 cases, with 15 per language and 15 per institute. It contains 14 bilingual pairs. The 20 answer cases were cross-checked from raw seeded rows. The 10 clarification and refusal labels describe expected application behavior for later testing.

Keep `eval/cases.json` reserved for evaluation. Use separately authored questions for planner examples and development checks.
