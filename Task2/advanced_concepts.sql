-- Task 2 (part 2): pitfalls, normalization, foreign keys and ACID transactions.
-- Run core_concepts.sql first: the normalization and join demos read its tables.
-- Note: some graphical tools ask to save pending changes before running PRAGMA.

PRAGMA foreign_keys = ON;

-- FIG null
DROP TABLE IF EXISTS contacts;
CREATE TABLE contacts (name TEXT NOT NULL, phone TEXT);
INSERT INTO contacts VALUES ('Asha', '98300-11111'), ('Ravi', NULL), ('Meera', '98300-22222');
SELECT name FROM contacts WHERE phone = NULL;
SELECT name FROM contacts WHERE phone IS NULL;
SELECT COUNT(*) AS count_all, COUNT(phone) AS count_phone FROM contacts;

-- FIG cross
SELECT COUNT(*) AS rows_without_on FROM employees, departments;
SELECT COUNT(*) AS rows_with_on FROM employees e JOIN departments d ON e.dept_id = d.dept_id;

-- FIG norm_flat all
DROP TABLE IF EXISTS emp_flat;
CREATE TABLE emp_flat (emp_id INTEGER PRIMARY KEY, full_name TEXT, dept_name TEXT);
INSERT INTO emp_flat VALUES (1, 'Asha Sen', 'IT'), (2, 'Ravi Das', 'IT'), (3, 'Meera Roy', 'HR'), (4, 'Kiran Paul', 'Finance'), (5, 'Neha Ghosh', 'Finance');
UPDATE emp_flat SET dept_name = 'Information Technology' WHERE emp_id = 1;
SELECT dept_name, COUNT(*) AS employees FROM emp_flat GROUP BY dept_name ORDER BY dept_name;
-- FIG norm_fixed all
BEGIN;
UPDATE departments SET dept_name = 'Information Technology' WHERE dept_id = 1;
SELECT d.dept_name, COUNT(*) AS employees FROM employees e JOIN departments d ON e.dept_id = d.dept_id GROUP BY d.dept_name ORDER BY d.dept_name;
ROLLBACK;

-- FIG foreign_keys all
DROP TABLE IF EXISTS demo_child;
DROP TABLE IF EXISTS demo_parent;
CREATE TABLE demo_parent (id INTEGER PRIMARY KEY, name TEXT);
CREATE TABLE demo_child (id INTEGER PRIMARY KEY, parent_id INTEGER REFERENCES demo_parent(id));
INSERT INTO demo_parent VALUES (1, 'Parent A');
PRAGMA foreign_keys = OFF;
INSERT INTO demo_child VALUES (1, 99);
PRAGMA foreign_keys = ON;
SELECT c.id, c.parent_id FROM demo_child c LEFT JOIN demo_parent p ON p.id = c.parent_id WHERE p.id IS NULL;
PRAGMA foreign_key_check;
-- TRY: INSERT INTO demo_child VALUES (2, 99)

-- FIG acid_commit all
DROP TABLE IF EXISTS accounts;
CREATE TABLE accounts (acc_id INTEGER PRIMARY KEY, holder TEXT NOT NULL, balance INTEGER NOT NULL CHECK (balance >= 0));
INSERT INTO accounts VALUES (1, 'Asha', 5000), (2, 'Ravi', 1000);
BEGIN;
UPDATE accounts SET balance = balance - 500 WHERE acc_id = 1;
UPDATE accounts SET balance = balance + 500 WHERE acc_id = 2;
COMMIT;
SELECT holder, balance FROM accounts ORDER BY acc_id;
-- FIG acid_rollback all
BEGIN;
UPDATE accounts SET balance = balance + 2000 WHERE acc_id = 1;
SELECT holder, balance FROM accounts ORDER BY acc_id;
-- TRY: UPDATE accounts SET balance = balance - 2000 WHERE acc_id = 2
ROLLBACK;
SELECT holder, balance, (SELECT SUM(balance) FROM accounts) AS total FROM accounts ORDER BY acc_id;

-- FIG float
SELECT 0.1 + 0.2 AS float_sum, (0.1 + 0.2) = 0.3 AS float_equal, ROUND(0.1 + 0.2, 2) = 0.3 AS rounded_equal, (10 + 20) = 30 AS integer_equal;
