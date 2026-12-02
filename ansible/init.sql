-- Minimal schema inferred from handle_save_decision. No old rows are copied.
CREATE TABLE IF NOT EXISTS emails (
    id SERIAL PRIMARY KEY,
    email TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS numbers (
    id SERIAL PRIMARY KEY,
    number TEXT NOT NULL UNIQUE
);
