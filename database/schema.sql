
PRAGMA foreign_keys = ON;

-- 1. Residents
CREATE TABLE IF NOT EXISTS residents (
    resident_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    flat_number TEXT NOT NULL UNIQUE,
    phone TEXT NOT NULL
);

-- 2. Clubhouse bookings
CREATE TABLE IF NOT EXISTS bookings (
    booking_id TEXT PRIMARY KEY,
    resident_id TEXT NOT NULL,
    booking_date TEXT NOT NULL,
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'confirmed',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (resident_id)
        REFERENCES residents(resident_id)
);

-- 3. Maintenance complaints
CREATE TABLE IF NOT EXISTS complaints (
    complaint_id TEXT PRIMARY KEY,
    resident_id TEXT NOT NULL,
    category TEXT NOT NULL,
    description TEXT NOT NULL,
    priority TEXT DEFAULT 'medium',
    status TEXT DEFAULT 'open',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (resident_id)
        REFERENCES residents(resident_id)
);

-- 4. Maintenance payments
CREATE TABLE IF NOT EXISTS payments (
    payment_id TEXT PRIMARY KEY,
    resident_id TEXT NOT NULL,
    amount REAL NOT NULL,
    due_date TEXT NOT NULL,
    payment_status TEXT DEFAULT 'pending',
    paid_date TEXT,
    FOREIGN KEY (resident_id)
        REFERENCES residents(resident_id)
);

-- 5. Long-term customer memories
CREATE TABLE IF NOT EXISTS memories (
    memory_id INTEGER PRIMARY KEY AUTOINCREMENT,
    resident_id TEXT NOT NULL,
    fact TEXT NOT NULL,
    category TEXT NOT NULL,
    consent_given INTEGER NOT NULL DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (resident_id)
        REFERENCES residents(resident_id)
);

-- 6. Conversation state
CREATE TABLE IF NOT EXISTS conversation_state (
    resident_id TEXT PRIMARY KEY,
    state_json TEXT NOT NULL DEFAULT '{}',
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (resident_id)
        REFERENCES residents(resident_id)
);

-- Indexes for frequently accessed records
CREATE INDEX IF NOT EXISTS idx_booking_resident
ON bookings(resident_id);

CREATE INDEX IF NOT EXISTS idx_complaint_resident
ON complaints(resident_id);

CREATE INDEX IF NOT EXISTS idx_payment_resident
ON payments(resident_id);

CREATE INDEX IF NOT EXISTS idx_memory_resident
ON memories(resident_id);
