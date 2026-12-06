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

INSERT INTO departments (dept_name) VALUES ('IT'), ('HR'), ('Finance');

INSERT INTO employees (full_name, dept_id, salary, hire_date) VALUES
    ('Asha Sen',   1, 60000, '2024-01-15'),
    ('Ravi Das',   1, 55000, '2024-03-01'),
    ('Meera Roy',  2, 45000, '2023-07-10'),
    ('Kiran Paul', 3, 52000, '2022-11-20'),
    ('Neha Ghosh', 3, 58000, '2023-02-05');

-- Q1: filtering and sorting
SELECT full_name, salary FROM employees WHERE salary > 50000 ORDER BY salary DESC;

-- Q2: join
SELECT e.full_name, d.dept_name FROM employees e INNER JOIN departments d ON e.dept_id = d.dept_id ORDER BY d.dept_name, e.full_name;

-- Q3: aggregation
SELECT d.dept_name, COUNT(*) AS headcount, AVG(e.salary) AS avg_salary FROM employees e JOIN departments d ON e.dept_id = d.dept_id GROUP BY d.dept_name ORDER BY d.dept_name;

-- Index and view
CREATE INDEX idx_employees_dept ON employees(dept_id);

CREATE VIEW dept_summary AS
SELECT d.dept_name, COUNT(e.emp_id) AS headcount, ROUND(AVG(e.salary), 2) AS avg_salary
FROM departments d LEFT JOIN employees e ON e.dept_id = d.dept_id
GROUP BY d.dept_name;

SELECT * FROM dept_summary ORDER BY dept_name;

-- Transaction: committed change
BEGIN;
UPDATE employees SET salary = salary * 1.10 WHERE dept_id = 1;
COMMIT;
SELECT full_name, salary FROM employees WHERE dept_id = 1 ORDER BY emp_id;

-- Transaction: rolled back change
BEGIN;
DELETE FROM employees;
ROLLBACK;
SELECT COUNT(*) AS employees_after_rollback FROM employees;
