-- Task 2: Core Concepts and Skills - employee database (SQLite)
-- Lines that start with "-- TRY:" are statements that are expected to FAIL.
-- To test one yourself, copy it without the "-- TRY:" prefix and run it.

PRAGMA foreign_keys = ON;

DROP VIEW IF EXISTS dept_summary;
DROP TABLE IF EXISTS employees;
DROP TABLE IF EXISTS departments;

CREATE TABLE departments (
    dept_id   INTEGER PRIMARY KEY,
    dept_name TEXT NOT NULL UNIQUE
);

CREATE TABLE employees (
    emp_id    INTEGER PRIMARY KEY,
    full_name TEXT NOT NULL,
    dept_id   INTEGER NOT NULL REFERENCES departments(dept_id),
    salary    REAL CHECK (salary > 0),
    hire_date TEXT DEFAULT CURRENT_DATE
);

INSERT INTO departments (dept_name) VALUES ('IT'), ('HR'), ('Finance'), ('Legal');

INSERT INTO employees (full_name, dept_id, salary, hire_date) VALUES
    ('Asha Sen',   1, 60000, '2024-01-15'),
    ('Ravi Das',   1, 55000, '2024-03-01'),
    ('Meera Roy',  2, 45000, '2023-07-10'),
    ('Kiran Paul', 3, 52000, '2022-11-20'),
    ('Neha Ghosh', 3, 58000, '2023-02-05');

-- FIG structure
PRAGMA table_info(departments);
PRAGMA table_info(employees);
PRAGMA foreign_key_list(employees);

-- FIG data
SELECT * FROM departments;
SELECT * FROM employees;

-- FIG constraints
-- TRY: INSERT INTO employees (full_name, dept_id, salary) VALUES ('Test', 99, 40000)
-- TRY: INSERT INTO employees (full_name, dept_id, salary) VALUES ('Test', 1, -5)
-- TRY: INSERT INTO employees (dept_id, salary) VALUES (1, 40000)
-- TRY: INSERT INTO departments (dept_name) VALUES ('IT')
-- TRY: DELETE FROM departments WHERE dept_id = 1

-- FIG queries
SELECT full_name, salary FROM employees WHERE salary > 50000 ORDER BY salary DESC;
SELECT full_name, hire_date FROM employees WHERE hire_date >= '2023-01-01' AND dept_id IN (1, 3) ORDER BY hire_date;

-- FIG joins
SELECT e.full_name, d.dept_name FROM employees e INNER JOIN departments d ON e.dept_id = d.dept_id ORDER BY d.dept_name, e.full_name;
SELECT d.dept_name, e.full_name FROM departments d LEFT JOIN employees e ON e.dept_id = d.dept_id ORDER BY d.dept_name, e.full_name;

-- FIG aggregation
SELECT d.dept_name, COUNT(*) AS headcount, AVG(e.salary) AS avg_salary, SUM(e.salary) AS payroll FROM employees e JOIN departments d ON e.dept_id = d.dept_id GROUP BY d.dept_name ORDER BY d.dept_name;
SELECT d.dept_name, COUNT(*) AS headcount FROM employees e JOIN departments d ON e.dept_id = d.dept_id GROUP BY d.dept_name HAVING COUNT(*) >= 2 ORDER BY d.dept_name;

CREATE INDEX idx_employees_dept ON employees(dept_id);

CREATE VIEW dept_summary AS
SELECT d.dept_name, COUNT(e.emp_id) AS headcount, ROUND(AVG(e.salary), 2) AS avg_salary
FROM departments d LEFT JOIN employees e ON e.dept_id = d.dept_id
GROUP BY d.dept_name;

-- FIG view_index
SELECT * FROM dept_summary ORDER BY dept_name;
SELECT type, name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY type, name;
EXPLAIN QUERY PLAN SELECT * FROM employees WHERE dept_id = 3;

-- FIG transactions all
BEGIN;
UPDATE employees SET salary = ROUND(salary * 1.10, 2) WHERE dept_id = 1;
COMMIT;
SELECT full_name, salary FROM employees WHERE dept_id = 1 ORDER BY emp_id;
-- Demonstration only: a DELETE without WHERE removes every row; ROLLBACK undoes it.
BEGIN;
DELETE FROM employees;
SELECT COUNT(*) AS rows_inside_transaction FROM employees;
ROLLBACK;
SELECT COUNT(*) AS rows_after_rollback FROM employees;
