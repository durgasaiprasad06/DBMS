"""Test suite: normal cases, boundary cases and error cases for every requirement (FR1-FR10, NFR1-NFR4)."""
import os
import sqlite3
import tempfile
import unittest
from datetime import date

import library as lib

D = date(2026, 1, 5)

REPORT_MISMATCH = ("SELECT b.book_id FROM books b WHERE b.available_copies != b.total_copies - "
                   "(SELECT COUNT(*) FROM loans l WHERE l.book_id = b.book_id AND l.returned_on IS NULL)")


def fresh():
    con = lib.init_db(lib.connect())
    ids = {"m1": lib.add_member(con, "Asha Sen", "asha@example.com"),
           "m2": lib.add_member(con, "Ravi Das", "ravi@example.com"),
           "b1": lib.add_book(con, "9780132350884", "Clean Code", "Software", ["Robert Martin"], 1),
           "b2": lib.add_book(con, "9781491950296", "Designing Data-Intensive Applications", "Databases", ["Martin Kleppmann"], 2)}
    return con, ids


def available(con, book_id):
    return con.execute("SELECT available_copies FROM books WHERE book_id = ?", (book_id,)).fetchone()[0]


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.con, self.id = fresh()

    def test_T01_member_unique_email(self):                      # FR1
        with self.assertRaises(lib.LibraryError):
            lib.add_member(self.con, "Copy", "asha@example.com")

    def test_T02_invalid_emails_rejected(self):                  # FR1
        for bad in ("plainaddress", "user@domain", "a b@c.com"):
            with self.subTest(email=bad), self.assertRaises(lib.LibraryError):
                lib.add_member(self.con, "Bad", bad)

    def test_T03_book_authors_and_isbn_rules(self):              # FR2
        b = lib.add_book(self.con, "9780596517748", "JavaScript: The Good Parts", "Software", ["Douglas Crockford", "Co Author"], 1)
        n = self.con.execute("SELECT COUNT(*) FROM book_authors WHERE book_id = ?", (b,)).fetchone()[0]
        self.assertEqual(n, 2)
        with self.assertRaises(lib.LibraryError):
            lib.add_book(self.con, "9780132350884", "Duplicate ISBN", "Software", [], 1)
        with self.assertRaises(lib.LibraryError):
            lib.add_book(self.con, "123", "Short ISBN", "Software", [], 1)

    def test_T04_issue_reduces_stock_and_sets_due_date(self):    # FR3
        loan = lib.issue_book(self.con, self.id["m1"], self.id["b1"], D)
        self.assertEqual(available(self.con, self.id["b1"]), 0)
        due = self.con.execute("SELECT due_on FROM loans WHERE loan_id = ?", (loan,)).fetchone()[0]
        self.assertEqual(due, "2026-01-19")

    def test_T05_no_copies_available(self):                      # FR3 (error)
        lib.issue_book(self.con, self.id["m1"], self.id["b1"], D)
        with self.assertRaisesRegex(lib.LibraryError, "No copies available"):
            lib.issue_book(self.con, self.id["m2"], self.id["b1"], D)

    def test_T06_loan_limit_of_three(self):                      # FR4 (boundary)
        extra = [lib.add_book(self.con, f"97800000000{i:02d}", f"Book {i}", "Misc", [], 1) for i in range(3)]
        for b in extra:
            lib.issue_book(self.con, self.id["m1"], b, D)
        with self.assertRaisesRegex(lib.LibraryError, "Loan limit"):
            lib.issue_book(self.con, self.id["m1"], self.id["b2"], D)

    def test_T07_suspended_member_blocked(self):                 # FR5
        lib.suspend_member(self.con, self.id["m1"])
        with self.assertRaisesRegex(lib.LibraryError, "suspended"):
            lib.issue_book(self.con, self.id["m1"], self.id["b1"], D)

    def test_T08_return_restores_stock(self):                    # FR6
        loan = lib.issue_book(self.con, self.id["m1"], self.id["b1"], D)
        lib.return_book(self.con, loan, date(2026, 1, 10))
        self.assertEqual(available(self.con, self.id["b1"]), 1)

    def test_T09_double_return_rejected(self):                   # FR6 (error)
        a = lib.issue_book(self.con, self.id["m1"], self.id["b2"], D)
        lib.issue_book(self.con, self.id["m2"], self.id["b2"], D)
        lib.return_book(self.con, a, date(2026, 1, 10))
        with self.assertRaises(lib.LibraryError):
            lib.return_book(self.con, a, date(2026, 1, 11))
        self.assertEqual(available(self.con, self.id["b2"]), 1)   # one copy is still out

    def test_T10_on_time_return_no_fine(self):                   # FR7
        loan = lib.issue_book(self.con, self.id["m1"], self.id["b1"], D)
        self.assertEqual(lib.return_book(self.con, loan, date(2026, 1, 12)), 0)

    def test_T11_late_return_fine(self):                         # FR7
        loan = lib.issue_book(self.con, self.id["m1"], self.id["b1"], D)
        self.assertEqual(lib.return_book(self.con, loan, date(2026, 1, 24)), 1000)   # 5 days x 200

    def test_T12_return_on_due_date_no_fine(self):               # FR7 (boundary)
        loan = lib.issue_book(self.con, self.id["m1"], self.id["b1"], D)
        self.assertEqual(lib.return_book(self.con, loan, date(2026, 1, 19)), 0)

    def test_T13_loan_history_cannot_be_deleted(self):           # FR8
        loan = lib.issue_book(self.con, self.id["m1"], self.id["b1"], D)
        with self.assertRaises(sqlite3.DatabaseError):
            self.con.execute("DELETE FROM loans WHERE loan_id = ?", (loan,))

    def test_T14_search_title_and_author(self):                  # FR9
        self.assertEqual([r["title"] for r in lib.search_books(self.con, "clean")], ["Clean Code"])
        self.assertEqual(len(lib.search_books(self.con, "kleppmann")), 1)

    def test_T15_sql_injection_is_harmless(self):                # FR9 / NFR3
        self.assertEqual(lib.search_books(self.con, "'; DROP TABLE books; --"), [])
        self.assertEqual(self.con.execute("SELECT COUNT(*) FROM books").fetchone()[0], 2)

    def test_T16_apostrophe_in_title(self):                      # edge case
        lib.add_book(self.con, "9780596000271", "O'Reilly Guide", "Misc", [], 1)
        self.assertEqual(len(lib.search_books(self.con, "O'Reilly")), 1)

    def test_T17_unknown_member_or_book(self):                   # error cases
        with self.assertRaises(lib.LibraryError):
            lib.issue_book(self.con, 999, self.id["b1"], D)
        with self.assertRaises(lib.LibraryError):
            lib.issue_book(self.con, self.id["m1"], 999, D)

    def test_T18_due_date_before_issue_date(self):               # NFR1
        with self.assertRaises(sqlite3.IntegrityError):
            self.con.execute("INSERT INTO loans (book_id, member_id, issued_on, due_on) VALUES (?, ?, '2026-02-01', '2026-01-01')",
                             (self.id["b2"], self.id["m1"]))

    def test_T19_overdue_report(self):                           # FR10
        lib.issue_book(self.con, self.id["m1"], self.id["b1"], date(2026, 1, 1))
        lib.issue_book(self.con, self.id["m2"], self.id["b2"], date(2026, 1, 20))
        rows = lib.overdue_report(self.con, date(2026, 1, 25))
        self.assertEqual([(r["full_name"], r["days_late"]) for r in rows], [("Asha Sen", 10)])

    def test_T20_member_activity_view(self):                     # FR10
        loan = lib.issue_book(self.con, self.id["m1"], self.id["b1"], D)
        lib.return_book(self.con, loan, date(2026, 1, 24))
        row = self.con.execute("SELECT * FROM v_member_activity WHERE member_id = ?", (self.id["m1"],)).fetchone()
        self.assertEqual((row["active_loans"], row["total_loans"], row["unpaid_paise"]), (0, 1, 1000))

    def test_T21_available_cannot_exceed_total(self):            # NFR1
        with self.assertRaises(sqlite3.IntegrityError):
            self.con.execute("UPDATE books SET available_copies = 5 WHERE book_id = ?", (self.id["b1"],))

    def test_T23_return_unknown_loan(self):                      # error case
        with self.assertRaisesRegex(lib.LibraryError, "does not exist"):
            lib.return_book(self.con, 999, D)

    def test_T24_availability_reconciles(self):                  # NFR1 (derived data stays correct)
        a = lib.issue_book(self.con, self.id["m1"], self.id["b2"], D)
        lib.issue_book(self.con, self.id["m2"], self.id["b2"], D)
        lib.return_book(self.con, a, date(2026, 1, 10))
        lib.issue_book(self.con, self.id["m1"], self.id["b1"], D)
        rows = self.con.execute(REPORT_MISMATCH).fetchall()
        self.assertEqual(rows, [])

    def test_T25_two_sessions_last_copy(self):                   # concurrency
        path = os.path.join(tempfile.mkdtemp(), "shared.db")
        a = lib.init_db(lib.connect(path))
        m1 = lib.add_member(a, "A", "a@example.com")
        m2 = lib.add_member(a, "B", "b@example.com")
        book = lib.add_book(a, "9780132350884", "Clean Code", "Software", [], 1)
        b = lib.connect(path)
        b.execute("PRAGMA busy_timeout = 100")
        a.execute("BEGIN IMMEDIATE")                              # session A holds the write lock
        a.execute("INSERT INTO loans (book_id, member_id, issued_on, due_on) VALUES (?, ?, '2026-01-05', '2026-01-19')", (book, m1))
        with self.assertRaises(sqlite3.OperationalError):         # session B must wait, then fails
            b.execute("INSERT INTO loans (book_id, member_id, issued_on, due_on) VALUES (?, ?, '2026-01-05', '2026-01-19')", (book, m2))
        b.rollback()
        a.commit()
        with self.assertRaisesRegex(lib.LibraryError, "No copies available"):
            lib.issue_book(b, m2, book, D)                        # after A commits the rule rejects B
        a.close()
        b.close()

    def test_T22_backup_matches_source(self):                    # NFR4
        lib.issue_book(self.con, self.id["m1"], self.id["b1"], D)
        path = os.path.join(tempfile.mkdtemp(), "backup.db")
        dst = sqlite3.connect(path)
        self.con.backup(dst)
        self.assertEqual(dst.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        for table in ("books", "members", "loans"):
            a = self.con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            self.assertEqual(a, dst.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
        dst.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
