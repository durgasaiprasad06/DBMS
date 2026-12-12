"""Application layer for the library database.

All SQL uses placeholders (?) so user input is never pasted into a statement.
Business rules live in triggers.sql; this module runs each operation as one
transaction and translates database errors into LibraryError messages that are
safe to show to a user.
"""
import sqlite3
import sys
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).parent
LOAN_DAYS = 14


class LibraryError(Exception):
    """A rule of the library was broken (the message is user friendly)."""


@contextmanager
def transaction(con):
    """Commit on success, roll back on failure, and convert rule violations to LibraryError."""
    try:
        with con:                       # sqlite3 connection context = commit / rollback
            yield
    except sqlite3.IntegrityError as exc:
        raise LibraryError(str(exc)) from exc


def connect(path=":memory:"):
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")   # off by default in SQLite, so set per connection
    return con


def init_db(con, triggers=True, indexes=True):
    con.executescript((HERE / "schema.sql").read_text())
    if indexes:
        con.executescript((HERE / "indexes.sql").read_text())
    if triggers:
        con.executescript((HERE / "triggers.sql").read_text())
    con.execute("PRAGMA foreign_keys = ON")
    return con


def _iso(day):
    if day is None:
        return date.today().isoformat()
    return day.isoformat() if isinstance(day, date) else str(day)


def add_member(con, full_name, email):
    with transaction(con):
        cur = con.execute("INSERT INTO members (full_name, email) VALUES (?, ?)", (full_name, email))
    return cur.lastrowid


def add_book(con, isbn, title, category, authors, copies=1):
    with transaction(con):
        con.execute("INSERT OR IGNORE INTO categories (name) VALUES (?)", (category,))
        cat_id = con.execute("SELECT category_id FROM categories WHERE name = ?", (category,)).fetchone()[0]
        cur = con.execute(
            "INSERT INTO books (isbn, title, category_id, total_copies, available_copies) VALUES (?, ?, ?, ?, ?)",
            (isbn, title, cat_id, copies, copies))
        for name in authors:
            con.execute("INSERT OR IGNORE INTO authors (full_name) VALUES (?)", (name,))
            author_id = con.execute("SELECT author_id FROM authors WHERE full_name = ?", (name,)).fetchone()[0]
            con.execute("INSERT INTO book_authors (book_id, author_id) VALUES (?, ?)", (cur.lastrowid, author_id))
    return cur.lastrowid


def issue_book(con, member_id, book_id, on=None, days=LOAN_DAYS):
    issued = _iso(on)
    due = (date.fromisoformat(issued) + timedelta(days=days)).isoformat()
    with transaction(con):
        cur = con.execute(
            "INSERT INTO loans (book_id, member_id, issued_on, due_on) VALUES (?, ?, ?, ?)",
            (book_id, member_id, issued, due))
    return cur.lastrowid


def return_book(con, loan_id, on=None):
    """Mark a loan as returned and return the fine in paise (0 if on time)."""
    with transaction(con):
        cur = con.execute("UPDATE loans SET returned_on = ? WHERE loan_id = ?", (_iso(on), loan_id))
        if cur.rowcount == 0:
            raise LibraryError(f"Loan {loan_id} does not exist")
        row = con.execute("SELECT amount_paise FROM fines WHERE loan_id = ?", (loan_id,)).fetchone()
    return row[0] if row else 0


def suspend_member(con, member_id):
    with transaction(con):
        con.execute("UPDATE members SET status = 'suspended' WHERE member_id = ?", (member_id,))


def search_books(con, term):
    like = f"%{term}%"
    return con.execute(
        "SELECT book_id, title, authors, available_copies FROM v_book_availability "
        "WHERE title LIKE ? OR authors LIKE ? ORDER BY title", (like, like)).fetchall()


def overdue_report(con, as_of):
    return con.execute(
        "SELECT l.loan_id, m.full_name, b.title, l.due_on, "
        "CAST(julianday(?) - julianday(l.due_on) AS INTEGER) AS days_late "
        "FROM loans l JOIN members m ON m.member_id = l.member_id JOIN books b ON b.book_id = l.book_id "
        "WHERE l.returned_on IS NULL AND l.due_on < ? ORDER BY days_late DESC, l.loan_id",
        (_iso(as_of), _iso(as_of))).fetchall()


def format_rows(rows):
    """Plain-text table for command-line output."""
    if not rows:
        return "(no rows)"
    head = rows[0].keys()
    data = [["NULL" if r[k] is None else str(r[k]) for k in head] for r in rows]
    ws = [max(len(h), *(len(d[i]) for d in data)) for i, h in enumerate(head)]
    line = lambda cells: " | ".join(c.ljust(ws[i]) for i, c in enumerate(cells))
    return "\n".join([line(head), "-+-".join("-" * w for w in ws)] + [line(d) for d in data])


def demo():
    """Scripted walk-through with fixed dates, so the output is the same on every run."""
    con = init_db(connect())
    show = lambda title, rows: print(f"\n== {title}\n{format_rows(rows)}")
    asha = add_member(con, "Asha Sen", "asha@example.com")
    ravi = add_member(con, "Ravi Das", "ravi@example.com")
    clean = add_book(con, "9780132350884", "Clean Code", "Software", ["Robert Martin"], 1)
    ddia = add_book(con, "9781491950296", "Designing Data-Intensive Applications", "Databases", ["Martin Kleppmann"], 2)
    sql = add_book(con, "9781449373320", "SQL Performance Explained", "Databases", ["Markus Winand"], 1)
    show("1. Catalogue after setup", con.execute("SELECT book_id, title, authors, total_copies, available_copies FROM v_book_availability").fetchall())

    a = issue_book(con, asha, clean, "2026-01-05")
    issue_book(con, asha, ddia, "2026-01-05")
    issue_book(con, asha, sql, "2026-01-05")
    show("2. After Asha borrows three books on 2026-01-05", con.execute("SELECT book_id, title, available_copies FROM v_book_availability").fetchall())

    print("\n== 3. Rules in action")
    for label, call in [("Asha tries a 4th loan", lambda: issue_book(con, asha, ddia, "2026-01-06")),
                        ("Ravi asks for Clean Code (0 copies)", lambda: issue_book(con, ravi, clean, "2026-01-06")),
                        ("Return an unknown loan", lambda: return_book(con, 999, "2026-01-06"))]:
        try:
            call()
        except LibraryError as exc:
            print(f"{label}: refused -> {exc}")

    fine = return_book(con, a, "2026-01-24")
    print(f"\n== 4. Asha returns Clean Code 5 days late: fine = {fine} paise (Rs {fine / 100:.2f})")
    try:
        return_book(con, a, "2026-01-25")
    except LibraryError as exc:
        print(f"Second return of the same loan: refused -> {exc}")

    show("5. Overdue report as of 2026-02-10", overdue_report(con, "2026-02-10"))
    show("6. Member activity view", con.execute("SELECT * FROM v_member_activity").fetchall())
    show("7. Search for 'data' (parameterised)", search_books(con, "data"))
    show("8. Injection attempt returns nothing and tables survive", search_books(con, "'; DROP TABLE books; --"))
    print("books table still holds", con.execute("SELECT COUNT(*) FROM books").fetchone()[0], "rows")
    show("9. Reconciliation: stored availability vs recomputed from open loans (expect no rows)", con.execute(
        "SELECT b.book_id, b.available_copies AS stored, b.total_copies - (SELECT COUNT(*) FROM loans l "
        "WHERE l.book_id = b.book_id AND l.returned_on IS NULL) AS recomputed FROM books b WHERE stored != recomputed").fetchall())


if __name__ == "__main__":
    if sys.argv[1:] == ["demo"]:
        demo()
    else:
        print("Usage: python library.py demo")
