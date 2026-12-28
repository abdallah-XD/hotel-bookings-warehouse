-- Runs inside one transaction. `stage` holds the months of this run, already typed.

-- Whatever these months held before is replaced, so a second run changes nothing.
DELETE FROM fact_booking WHERE arrival_key / 100 IN (SELECT DISTINCT CAST(REPLACE(arrival_month, '-', '') AS INTEGER) FROM stage);
DELETE FROM rejected_booking WHERE arrival_month IN (SELECT DISTINCT arrival_month FROM stage);

INSERT INTO rejected_booking (booking_key, reason, arrival_month, raw)
SELECT booking_key, 'negative daily rate', arrival_month, raw FROM stage WHERE rate_cents < 0
UNION ALL
SELECT booking_key, 'no guests', arrival_month, raw FROM stage WHERE adults + children + babies = 0
UNION ALL
SELECT booking_key, 'unknown status', arrival_month, raw FROM stage WHERE status NOT IN ('Check-Out', 'Canceled', 'No-Show')
UNION ALL
SELECT booking_key, 'status and cancelled flag disagree', arrival_month, raw FROM stage WHERE (status = 'Check-Out') = (is_canceled = 1);

INSERT INTO dim_hotel (name) SELECT DISTINCT hotel FROM stage WHERE true ON CONFLICT DO NOTHING;
INSERT INTO dim_country (code) SELECT DISTINCT country FROM stage WHERE true ON CONFLICT DO NOTHING;
INSERT INTO dim_channel (market_segment, distribution_channel) SELECT DISTINCT market_segment, distribution_channel FROM stage WHERE true ON CONFLICT DO NOTHING;
INSERT INTO dim_terms (customer_type, deposit_type) SELECT DISTINCT customer_type, deposit_type FROM stage WHERE true ON CONFLICT DO NOTHING;
INSERT INTO dim_date (date_key, full_date, year, quarter, month, weekday, is_weekend)
SELECT CAST(REPLACE(day, '-', '') AS INTEGER), day, CAST(SUBSTR(day, 1, 4) AS INTEGER), (CAST(SUBSTR(day, 6, 2) AS INTEGER) + 2) / 3, CAST(SUBSTR(day, 6, 2) AS INTEGER),
       (CAST(STRFTIME('%w', day) AS INTEGER) + 6) % 7 + 1, STRFTIME('%w', day) IN ('0', '6')
FROM (SELECT arrival_date AS day FROM stage UNION SELECT status_date FROM stage) WHERE true ON CONFLICT DO NOTHING;

INSERT INTO fact_booking
SELECT s.booking_key, CAST(REPLACE(s.arrival_date, '-', '') AS INTEGER), CAST(REPLACE(s.status_date, '-', '') AS INTEGER),
       h.hotel_key, c.country_key, n.channel_key, t.terms_key, s.status, s.lead_days, s.nights, s.adults + s.children + s.babies,
       s.rate_cents * s.nights, CASE WHEN s.status = 'Check-Out' THEN s.rate_cents * s.nights ELSE 0 END
FROM stage s
JOIN dim_hotel h ON h.name = s.hotel
JOIN dim_country c ON c.code = s.country
JOIN dim_channel n ON n.market_segment = s.market_segment AND n.distribution_channel = s.distribution_channel
JOIN dim_terms t ON t.customer_type = s.customer_type AND t.deposit_type = s.deposit_type
WHERE s.booking_key NOT IN (SELECT booking_key FROM rejected_booking);
