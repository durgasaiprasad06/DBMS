# Library Management Database

Database Administrator internship, Task 3: Practical Implementation Project.

A library database in SQLite with business rules enforced by the database itself, a small Python
application layer, 25 automated tests, a performance benchmark and a backup and recovery drill.

## What it does
- Registers members (unique, valid email) and catalogues books with several authors and a category.
- Issues books (14-day loans) and records returns.
- Enforces the library rules inside the database: no stock, no loan; maximum 3 active loans per
  member; suspended members cannot borrow; a loan can be returned only once; loan history cannot be deleted.
- Charges a fine of 200 paise (Rs 2) per late day, stored as an integer.
- Reports: overdue loans, member activity, popular books, availability.

## Files
| File | Purpose |
|---|---|
| `schema.sql` | Tables, constraints and views |
| `triggers.sql` | Business rules (5 triggers) |
| `indexes.sql` | 3 performance indexes (2 partial) |
| `library.py` | Application layer (parameterised SQL, transactions, demo) |
| `test_library.py` | 25 tests: normal, boundary, error, security, consistency, concurrency, recovery |
| `benchmark.py` | Timing with 200,000 loans, before and after the indexes |
| `recovery_drill.py` | Backup, accidental DROP TABLE, restore, verification |

## Run it
Requires Python 3.9 or later (standard library only).

```
python library.py demo        # scripted walk-through with fixed dates
python test_library.py        # run all 25 tests
python benchmark.py           # about 30 seconds; timings differ on every computer
python recovery_drill.py      # backup and restore drill
```

## Design decisions (short form)
1. **SQLite**: zero set-up and bundled with Python; the same SQL concepts apply to server databases.
2. **Rules as triggers and constraints**, not only in Python, so every client obeys them.
3. **Money as integer paise**, never floating point.
4. **Dates as ISO text** (YYYY-MM-DD), because SQLite has no date type and ISO text sorts correctly.
5. **Partial indexes** on open loans only (about 2% of the table in the benchmark).
6. **Parameterised queries** everywhere, to prevent SQL injection.
7. `books.available_copies` is stored (derived) data for speed; triggers keep it correct and a
   reconciliation query in the demo and in test T24 proves it.

## Add a new business rule
1. Write a failing test in `test_library.py`.
2. Add the rule to `triggers.sql` (or a CHECK in `schema.sql`).
3. Run `python test_library.py` until all tests pass.
4. Record the decision in the commit message.

## Troubleshooting
- `FOREIGN KEY constraint failed`: foreign keys are enforced only when `PRAGMA foreign_keys = ON`
  is set on the connection; `library.connect()` does this.
- `database is locked`: another session holds a write transaction; wait or retry.
- `destination database is in use` during a restore: close other sessions and roll back open
  transactions first (see `recovery_drill.py`).

## Limitations
SQLite has a single writer and no user accounts; email validation is a basic pattern check;
the benchmark uses synthetic random data.
