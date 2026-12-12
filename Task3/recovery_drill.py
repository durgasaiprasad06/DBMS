"""Disaster-recovery drill: backup, blocked delete, accidental DROP TABLE, restore, verify."""
import os
import sqlite3
import tempfile

import library as lib

folder = tempfile.mkdtemp()
live, backup = os.path.join(folder, "library.db"), os.path.join(folder, "backup.db")
con = lib.init_db(lib.connect(live))
m = lib.add_member(con, "Asha Sen", "asha@example.com")
b = lib.add_book(con, "9780132350884", "Clean Code", "Software", ["Robert Martin"], 2)
loan = lib.issue_book(con, m, b, "2026-01-05")
lib.return_book(con, loan, "2026-01-24")                       # late: creates a fine


def counts(c):
    return {t: c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("members", "books", "loans", "fines")}


print("1. Live database      :", counts(con))
bk = sqlite3.connect(backup)
con.backup(bk)
print("2. Backup taken       :", counts(bk), "| integrity_check =", bk.execute("PRAGMA integrity_check").fetchone()[0])
try:
    con.execute("DELETE FROM loans")
except sqlite3.DatabaseError as exc:
    print("3. DELETE FROM loans  : blocked ->", exc)
con.rollback()                                                  # never leave a transaction open
con.execute("DROP TABLE fines")                                 # simulated human error
try:
    con.execute("SELECT * FROM v_member_activity").fetchall()
except sqlite3.DatabaseError as exc:
    print("4. After DROP fines   : view fails ->", exc)
con.close()                                                     # a restore needs exclusive access:
con = lib.connect(live)                                         # close the old session, open a clean one
bk.backup(con)                                                  # restore from the verified backup
print("5. Restored from backup:", counts(con))
row = con.execute("SELECT active_loans, total_loans, unpaid_paise FROM v_member_activity").fetchone()
print("6. View works again   : active =", row[0], "| total =", row[1], "| unpaid fines =", row[2], "paise")
print("   integrity_check    :", con.execute("PRAGMA integrity_check").fetchone()[0],
      "| foreign_key_check rows:", len(con.execute("PRAGMA foreign_key_check").fetchall()))
