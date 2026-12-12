"""Performance benchmark: 200,000 loans, queries before and after the indexes in indexes.sql.

Also measures the price of the indexes (insert speed and file size).
Run:  python benchmark.py        (about 30 seconds; timings differ on every computer)
"""
import json
import os
import random
import sqlite3
import tempfile
import time
from datetime import date, timedelta
from pathlib import Path

import library as lib

random.seed(42)
MEMBERS, BOOKS, LOANS, EXTRA = 3000, 10000, 200000, 20000
path = os.path.join(tempfile.mkdtemp(), "bench.db")
con = lib.init_db(lib.connect(path), triggers=False, indexes=False)   # bulk load: tables only

con.execute("INSERT INTO categories (name) VALUES ('Misc')")
con.executemany("INSERT INTO members (full_name, email) VALUES (?, ?)",
                [(f"Member {i}", f"member{i}@example.com") for i in range(MEMBERS)])
con.executemany("INSERT INTO books (isbn, title, category_id, total_copies, available_copies) VALUES (?, ?, 1, 5, 5)",
                [(f"{9780000000000 + i}", f"Book {i}") for i in range(BOOKS)])


def make_loans(n):
    base, rows = date(2025, 1, 1), []
    for _ in range(n):
        issued = base + timedelta(days=random.randint(0, 700))
        due = issued + timedelta(days=14)
        returned = None if random.random() < 0.02 else (issued + timedelta(days=random.randint(1, 20))).isoformat()
        rows.append((random.randint(1, BOOKS), random.randint(1, MEMBERS), issued.isoformat(), due.isoformat(), returned))
    return rows


SQL_INS = "INSERT INTO loans (book_id, member_id, issued_on, due_on, returned_on) VALUES (?, ?, ?, ?, ?)"


def timed_insert(n):
    rows = make_loans(n)
    start = time.perf_counter()
    con.executemany(SQL_INS, rows)
    con.commit()
    return n / (time.perf_counter() - start)


insert_rate_before = timed_insert(LOANS)            # no secondary indexes yet
open_loans = con.execute("SELECT COUNT(*) FROM loans WHERE returned_on IS NULL").fetchone()[0]

QUERIES = {
    "Q1 active loans of one member (used by the loan-limit rule)":
        ("SELECT COUNT(*) FROM loans WHERE member_id = ? AND returned_on IS NULL", lambda: (random.randint(1, MEMBERS),), 100),
    "Q2 overdue open loans on 2026-12-01":
        ("SELECT loan_id, member_id, due_on FROM loans WHERE returned_on IS NULL AND due_on < '2026-12-01'", lambda: (), 20),
    "Q3 number of loans of one book":
        ("SELECT COUNT(*) FROM loans WHERE book_id = ?", lambda: (random.randint(1, BOOKS),), 100),
}


def measure():
    out = {}
    for name, (sql, args, reps) in QUERIES.items():
        plan = con.execute("EXPLAIN QUERY PLAN " + sql, args()).fetchone()[3]
        start = time.perf_counter()
        for _ in range(reps):
            rows = con.execute(sql, args()).fetchall()
        out[name] = (plan, (time.perf_counter() - start) * 1000 / reps, len(rows))
    return out


before = measure()
size_before = os.path.getsize(path) / 1024 / 1024
con.executescript(Path(lib.HERE / "indexes.sql").read_text())
con.commit()
size_after = os.path.getsize(path) / 1024 / 1024
after = measure()
insert_rate_after = timed_insert(EXTRA)             # now every insert also updates 3 indexes

print(f"Loans: {LOANS:,} ({open_loans:,} still open) | members: {MEMBERS:,} | books: {BOOKS:,}")
res = {}
for name in QUERIES:
    (p1, t1, n1), (p2, t2, n2) = before[name], after[name]
    print(f"\n{name}  [returns {n2:,} row(s) on the last run]")
    print(f"  before: {p1}")
    print(f"          {t1:9.3f} ms per query")
    print(f"  after : {p2}")
    print(f"          {t2:9.3f} ms per query  ({t1 / t2:,.0f}x faster)")
    res[name] = {"before_ms": t1, "after_ms": t2, "rows": n2, "plan_before": p1, "plan_after": p2}
print(f"\nCost of the indexes")
print(f"  database file : {size_before:.1f} MB -> {size_after:.1f} MB (+{size_after - size_before:.1f} MB)")
print(f"  insert speed  : {insert_rate_before:,.0f} rows/s -> {insert_rate_after:,.0f} rows/s "
      f"({(1 - insert_rate_after / insert_rate_before) * 100:.0f}% slower)")
json.dump({"queries": res, "size_before": size_before, "size_after": size_after, "open": open_loans,
           "ins_before": insert_rate_before, "ins_after": insert_rate_after},
          open(Path(__file__).with_name("bench_result.json") if os.environ.get("SAVE_BENCH") else os.devnull, "w"))
