"""Task 2 (part 3): index performance, backup, accidental delete and recovery (SQLite)."""
import json, os, sqlite3, time

DB, BK = "demo_big.db", "demo_backup.db"
for f in (DB, BK):
    if os.path.exists(f):
        os.remove(f)

con = sqlite3.connect(DB)
con.execute("CREATE TABLE employees_big (emp_id INTEGER PRIMARY KEY, full_name TEXT NOT NULL, "
            "dept_id INTEGER NOT NULL, salary INTEGER NOT NULL)")
rows = [(i, f"Employee {i:06d}", i % 4 + 1, 30000 + (i * 37) % 50000) for i in range(1, 100001)]
con.executemany("INSERT INTO employees_big VALUES (?, ?, ?, ?)", rows)
con.commit()

SQL = "SELECT * FROM employees_big WHERE full_name = ?"
keys = [f"Employee {n:06d}" for n in range(1500, 100000, 1999)]   # 50 spread-out keys

def plan():
    return con.execute("EXPLAIN QUERY PLAN " + SQL, (keys[0],)).fetchone()[3]

def timed(repeat):
    start = time.perf_counter()
    for _ in range(repeat):
        for k in keys:
            con.execute(SQL, (k,)).fetchall()
    return (time.perf_counter() - start) * 1000 / (repeat * len(keys)), repeat * len(keys)

print(f"Table employees_big: {con.execute('SELECT COUNT(*) FROM employees_big').fetchone()[0]:,} rows")
print("Query: " + SQL)
print()
print("1) Without an index")
print("   plan: " + plan())
t1, n1 = timed(1)
print(f"   average: {t1:.3f} ms per query ({n1} queries)")
print()
print("2) After CREATE INDEX idx_big_name ON employees_big(full_name)")
con.execute("CREATE INDEX idx_big_name ON employees_big(full_name)")
print("   plan: " + plan())
t2, n2 = timed(20)
print(f"   average: {t2:.3f} ms per query ({n2} queries)")
print()
print(f"Speed-up: about {t1 / t2:,.0f} times faster")
print("(timings depend on the computer and change slightly on every run)")

print()
print("Backup and recovery")
before = con.execute("SELECT COUNT(*) FROM employees_big").fetchone()[0]
bk = sqlite3.connect(BK)
con.backup(bk)
check = bk.execute("PRAGMA integrity_check").fetchone()[0]
print(f"   rows before backup      : {before:,}")
print(f"   backup file             : {BK} ({os.path.getsize(BK) / 1024 / 1024:.1f} MB)")
print(f"   integrity_check (backup): {check}")
con.execute("DELETE FROM employees_big WHERE dept_id = 1")
con.commit()
after = con.execute("SELECT COUNT(*) FROM employees_big").fetchone()[0]
print(f"   accidental DELETE ... WHERE dept_id = 1 -> rows now: {after:,}  ({before - after:,} lost)")
bk.backup(con)
restored = con.execute("SELECT COUNT(*) FROM employees_big").fetchone()[0]
print(f"   restored from backup     -> rows now: {restored:,}")
print(f"   integrity_check (live)  : {con.execute('PRAGMA integrity_check').fetchone()[0]}")

ISO = "demo_iso.db"
if os.path.exists(ISO):
    os.remove(ISO)
a = sqlite3.connect(ISO, isolation_level=None)
b = sqlite3.connect(ISO, isolation_level=None, timeout=1)
a.execute("CREATE TABLE accounts (acc_id INTEGER PRIMARY KEY, holder TEXT, balance INTEGER)")
a.execute("INSERT INTO accounts VALUES (1, 'Asha', 4500)")
get = lambda c: c.execute("SELECT balance FROM accounts WHERE acc_id = 1").fetchone()[0]
print()
print("Isolation and durability (two connections to the same file)")
a.execute("BEGIN")
a.execute("UPDATE accounts SET balance = balance + 2000 WHERE acc_id = 1")
print(f"   connection A, inside its open transaction : {get(a)}")
print(f"   connection B, reading at the same moment  : {get(b)}")
a.execute("COMMIT")
print(f"   connection B, after A commits             : {get(b)}")
a.close(); b.close()
c = sqlite3.connect(ISO)
print(f"   new connection after closing all (durable): {get(c)}")
c.close()
json.dump({"t1": t1, "t2": t2, "n1": n1, "n2": n2, "speedup": t1 / t2, "before": before,
           "after": after, "restored": restored, "size_mb": os.path.getsize(BK) / 1024 / 1024},
          open("perf.json", "w"))
