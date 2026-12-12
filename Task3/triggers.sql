-- Business rules enforced inside the database, so that every client obeys them.

-- Rules checked before a loan is created: suspended member, loan limit, stock.
CREATE TRIGGER trg_loans_before_insert
BEFORE INSERT ON loans
BEGIN
    SELECT RAISE(ABORT, 'Member is suspended')
    WHERE (SELECT status FROM members WHERE member_id = NEW.member_id) = 'suspended';

    SELECT RAISE(ABORT, 'Loan limit reached (3 active loans)')
    WHERE (SELECT COUNT(*) FROM loans
           WHERE member_id = NEW.member_id AND returned_on IS NULL) >= 3;

    SELECT RAISE(ABORT, 'No copies available')
    WHERE (SELECT available_copies FROM books WHERE book_id = NEW.book_id) < 1;
END;

-- A new loan takes one copy off the shelf.
CREATE TRIGGER trg_loans_after_insert
AFTER INSERT ON loans
BEGIN
    UPDATE books SET available_copies = available_copies - 1 WHERE book_id = NEW.book_id;
END;

-- A loan can be returned only once.
CREATE TRIGGER trg_loans_return_once
BEFORE UPDATE OF returned_on ON loans
WHEN OLD.returned_on IS NOT NULL
BEGIN
    SELECT RAISE(ABORT, 'Loan already returned');
END;

-- Loan history is kept for audit: rows can never be deleted.
CREATE TRIGGER trg_loans_no_delete
BEFORE DELETE ON loans
BEGIN
    SELECT RAISE(ABORT, 'Loan history cannot be deleted');
END;

-- A return puts the copy back and records a fine of 200 paise (Rs 2) per late day.
CREATE TRIGGER trg_loans_return
AFTER UPDATE OF returned_on ON loans
WHEN OLD.returned_on IS NULL AND NEW.returned_on IS NOT NULL
BEGIN
    UPDATE books SET available_copies = available_copies + 1 WHERE book_id = NEW.book_id;

    INSERT INTO fines (loan_id, amount_paise)
    SELECT NEW.loan_id,
           CAST(julianday(NEW.returned_on) - julianday(NEW.due_on) AS INTEGER) * 200
    WHERE NEW.returned_on > NEW.due_on;
END;
