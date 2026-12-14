CREATE TABLE institute (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL
);

CREATE TABLE batches (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE students (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    batch_id INTEGER NOT NULL REFERENCES batches(id),
    UNIQUE (id, batch_id)
);

CREATE TABLE fee_invoices (
    id TEXT PRIMARY KEY,
    student_id INTEGER NOT NULL REFERENCES students(id),
    due_on TEXT NOT NULL,
    amount_paise INTEGER NOT NULL CHECK (amount_paise > 0)
);

CREATE TABLE payments (
    id INTEGER PRIMARY KEY,
    invoice_id TEXT NOT NULL REFERENCES fee_invoices(id),
    posted_on TEXT NOT NULL,
    amount_paise INTEGER NOT NULL CHECK (amount_paise > 0)
);

CREATE TABLE classes (
    id INTEGER PRIMARY KEY,
    batch_id INTEGER NOT NULL REFERENCES batches(id),
    held_on TEXT NOT NULL,
    starts_at TEXT NOT NULL,
    UNIQUE (id, batch_id),
    UNIQUE (batch_id, held_on, starts_at)
);

CREATE TABLE attendance (
    student_id INTEGER NOT NULL,
    class_id INTEGER NOT NULL,
    batch_id INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('present', 'absent')),
    PRIMARY KEY (student_id, class_id),
    FOREIGN KEY (student_id, batch_id) REFERENCES students(id, batch_id),
    FOREIGN KEY (class_id, batch_id) REFERENCES classes(id, batch_id)
);
