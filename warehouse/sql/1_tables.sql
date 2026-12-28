-- One row for each value people filter by, and one row for each booking.
CREATE TABLE IF NOT EXISTS dim_date (
    date_key INTEGER PRIMARY KEY,          -- 20170814
    full_date TEXT NOT NULL UNIQUE,
    year INTEGER NOT NULL,
    quarter INTEGER NOT NULL CHECK (quarter BETWEEN 1 AND 4),
    month INTEGER NOT NULL CHECK (month BETWEEN 1 AND 12),
    weekday INTEGER NOT NULL CHECK (weekday BETWEEN 1 AND 7),  -- Monday is 1
    is_weekend INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS dim_hotel (hotel_key INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS dim_country (country_key INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS dim_channel (
    channel_key INTEGER PRIMARY KEY, market_segment TEXT NOT NULL, distribution_channel TEXT NOT NULL, UNIQUE (market_segment, distribution_channel)
);
CREATE TABLE IF NOT EXISTS dim_terms (
    terms_key INTEGER PRIMARY KEY, customer_type TEXT NOT NULL, deposit_type TEXT NOT NULL, UNIQUE (customer_type, deposit_type)
);

CREATE TABLE IF NOT EXISTS fact_booking (
    booking_key TEXT PRIMARY KEY,
    arrival_key INTEGER NOT NULL REFERENCES dim_date,
    status_key INTEGER NOT NULL REFERENCES dim_date,
    hotel_key INTEGER NOT NULL REFERENCES dim_hotel,
    country_key INTEGER NOT NULL REFERENCES dim_country,
    channel_key INTEGER NOT NULL REFERENCES dim_channel,
    terms_key INTEGER NOT NULL REFERENCES dim_terms,
    status TEXT NOT NULL CHECK (status IN ('Check-Out', 'Canceled', 'No-Show')),
    lead_days INTEGER NOT NULL CHECK (lead_days >= 0),
    nights INTEGER NOT NULL CHECK (nights >= 0),
    guests INTEGER NOT NULL CHECK (guests >= 0),
    booked_cents INTEGER NOT NULL CHECK (booked_cents >= 0),  -- daily rate x nights, whatever happened later
    earned_cents INTEGER NOT NULL CHECK (earned_cents >= 0),  -- the same, only when the guest stayed
    CHECK (earned_cents = CASE WHEN status = 'Check-Out' THEN booked_cents ELSE 0 END)
);
CREATE INDEX IF NOT EXISTS fact_by_arrival ON fact_booking (arrival_key);

-- Rows that break a rule are kept here with the reason, so nothing disappears quietly.
CREATE TABLE IF NOT EXISTS rejected_booking (booking_key TEXT NOT NULL, reason TEXT NOT NULL, arrival_month TEXT NOT NULL, raw TEXT NOT NULL, PRIMARY KEY (booking_key, reason));

CREATE TABLE IF NOT EXISTS load_run (
    run_id INTEGER PRIMARY KEY, started_at TEXT NOT NULL, source TEXT NOT NULL, source_sha256 TEXT NOT NULL,
    months TEXT NOT NULL, rows_read INTEGER NOT NULL, rows_loaded INTEGER NOT NULL, rows_rejected INTEGER NOT NULL
);
