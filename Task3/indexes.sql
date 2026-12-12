-- Performance indexes (kept separate so that benchmark.py can measure them with and without).
-- Partial indexes cover only open loans (returned_on IS NULL): a small fraction of the table.
CREATE INDEX IF NOT EXISTS idx_loans_member_open ON loans(member_id) WHERE returned_on IS NULL;
CREATE INDEX IF NOT EXISTS idx_loans_due_open    ON loans(due_on)    WHERE returned_on IS NULL;
CREATE INDEX IF NOT EXISTS idx_loans_book        ON loans(book_id);
