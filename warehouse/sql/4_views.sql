-- What people ask for. Dashboards read these and never repeat the rules.
DROP VIEW IF EXISTS revenue_by_month;
CREATE VIEW revenue_by_month AS
SELECT h.name AS hotel, d.year, d.month, COUNT(*) AS bookings, ROUND(100.0 * SUM(f.status <> 'Check-Out') / COUNT(*), 1) AS lost_percent,
       SUM(f.booked_cents) / 100.0 AS booked, SUM(f.earned_cents) / 100.0 AS earned, (SUM(f.booked_cents) - SUM(f.earned_cents)) / 100.0 AS lost
FROM fact_booking f JOIN dim_date d ON d.date_key = f.arrival_key JOIN dim_hotel h USING (hotel_key)
GROUP BY h.name, d.year, d.month;

DROP VIEW IF EXISTS revenue_by_channel;
CREATE VIEW revenue_by_channel AS
SELECT c.market_segment, COUNT(*) AS bookings, ROUND(100.0 * SUM(f.status <> 'Check-Out') / COUNT(*), 1) AS lost_percent,
       SUM(f.booked_cents) / 100.0 AS booked, SUM(f.earned_cents) / 100.0 AS earned
FROM fact_booking f JOIN dim_channel c USING (channel_key)
GROUP BY c.market_segment;
