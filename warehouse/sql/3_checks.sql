-- Each query counts what should not exist. One answer above zero stops the load, and the warehouse stays as it was.

-- every booking is either loaded or rejected
SELECT ABS((SELECT COUNT(*) FROM stage) - (SELECT COUNT(*) FROM stage WHERE booking_key IN (SELECT booking_key FROM fact_booking)) - (SELECT COUNT(*) FROM stage WHERE booking_key IN (SELECT booking_key FROM rejected_booking)));

-- no booking is both loaded and rejected
SELECT COUNT(*) FROM fact_booking WHERE booking_key IN (SELECT booking_key FROM rejected_booking);

-- money in the warehouse equals money in the source, to the cent
SELECT ABS((SELECT COALESCE(SUM(rate_cents * nights), 0) FROM stage WHERE booking_key NOT IN (SELECT booking_key FROM rejected_booking)) - (SELECT COALESCE(SUM(booked_cents), 0) FROM fact_booking WHERE booking_key IN (SELECT booking_key FROM stage)));

-- nobody checks out before arriving
SELECT COUNT(*) FROM stage WHERE status = 'Check-Out' AND status_date < arrival_date;

-- at most one row in a hundred is rejected, and a small load may reject ten
SELECT MAX(0, (SELECT COUNT(DISTINCT booking_key) FROM rejected_booking WHERE booking_key IN (SELECT booking_key FROM stage)) - MAX(10, (SELECT COUNT(*) FROM stage) / 100));
