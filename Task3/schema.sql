-- Library Management Database (SQLite) - tables and views.
-- Money is stored as integer paise (100 paise = 1 rupee) to avoid floating point errors.
-- Dates are stored as ISO text (YYYY-MM-DD) so that text order equals date order.

PRAGMA foreign_keys = ON;

CREATE TABLE categories (
    category_id INTEGER PRIMARY KEY,
    name        TEXT NOT NULL UNIQUE
);

CREATE TABLE authors (
    author_id INTEGER PRIMARY KEY,
    full_name TEXT NOT NULL UNIQUE
);

CREATE TABLE books (
    book_id          INTEGER PRIMARY KEY,
    isbn             TEXT    NOT NULL UNIQUE CHECK (length(isbn) IN (10, 13)),
    title            TEXT    NOT NULL,
    category_id      INTEGER NOT NULL REFERENCES categories(category_id),
    total_copies     INTEGER NOT NULL CHECK (total_copies >= 0),
    available_copies INTEGER NOT NULL CHECK (available_copies >= 0),
    CHECK (available_copies <= total_copies)
);

-- Many-to-many link: a book can have several authors and an author several books.
CREATE TABLE book_authors (
    book_id   INTEGER NOT NULL REFERENCES books(book_id)     ON DELETE CASCADE,
    author_id INTEGER NOT NULL REFERENCES authors(author_id),
    PRIMARY KEY (book_id, author_id)
);

CREATE TABLE members (
    member_id INTEGER PRIMARY KEY,
    full_name TEXT NOT NULL,
    email     TEXT NOT NULL UNIQUE CHECK (email LIKE '_%@_%._%' AND email NOT LIKE '% %'),
    joined_on TEXT NOT NULL DEFAULT (date('now')),
    status    TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'suspended'))
);

CREATE TABLE loans (
    loan_id     INTEGER PRIMARY KEY,
    book_id     INTEGER NOT NULL REFERENCES books(book_id),
    member_id   INTEGER NOT NULL REFERENCES members(member_id),
    issued_on   TEXT    NOT NULL,
    due_on      TEXT    NOT NULL CHECK (due_on >= issued_on),
    returned_on TEXT    CHECK (returned_on IS NULL OR returned_on >= issued_on)
);

CREATE TABLE fines (
    fine_id      INTEGER PRIMARY KEY,
    loan_id      INTEGER NOT NULL UNIQUE REFERENCES loans(loan_id),
    amount_paise INTEGER NOT NULL CHECK (amount_paise > 0),
    paid         INTEGER NOT NULL DEFAULT 0 CHECK (paid IN (0, 1))
);

-- Books with their authors and current availability.
CREATE VIEW v_book_availability AS
SELECT b.book_id, b.title, c.name AS category,
       group_concat(a.full_name, ', ') AS authors,
       b.total_copies, b.available_copies
FROM books b
JOIN categories c        ON c.category_id = b.category_id
LEFT JOIN book_authors ba ON ba.book_id = b.book_id
LEFT JOIN authors a       ON a.author_id = ba.author_id
GROUP BY b.book_id;

-- One row per member: current loans, lifetime loans and unpaid fines.
CREATE VIEW v_member_activity AS
SELECT m.member_id, m.full_name, m.status,
       (SELECT COUNT(*) FROM loans l WHERE l.member_id = m.member_id AND l.returned_on IS NULL) AS active_loans,
       (SELECT COUNT(*) FROM loans l WHERE l.member_id = m.member_id) AS total_loans,
       COALESCE((SELECT SUM(f.amount_paise) FROM fines f JOIN loans l ON l.loan_id = f.loan_id
                 WHERE l.member_id = m.member_id AND f.paid = 0), 0) AS unpaid_paise
FROM members m;

-- Books ranked by how often they were borrowed (LEFT JOIN keeps never-borrowed books).
CREATE VIEW v_popular_books AS
SELECT b.title, COUNT(l.loan_id) AS times_borrowed
FROM books b LEFT JOIN loans l ON l.book_id = b.book_id
GROUP BY b.book_id
ORDER BY times_borrowed DESC, b.title;
