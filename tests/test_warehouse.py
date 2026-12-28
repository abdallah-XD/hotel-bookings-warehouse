import csv
import gzip
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from warehouse.load import CheckFailed, load
from warehouse.source import BadSource, read

ROOT = Path(__file__).resolve().parent.parent
FULL = ROOT / "data" / "hotel_bookings.csv.gz"


@pytest.fixture(scope="session")
def table():
    """Every fortieth booking, with the repeated ones that come with it."""
    with gzip.open(FULL, "rt", encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    return rows[::40] + rows[:40] + rows[:3]


@pytest.fixture
def write(tmp_path):
    def make(rows, name="bookings.csv"):
        path = tmp_path / name
        with open(path, "w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
        return path
    return make


def ask(target, query):
    link = sqlite3.connect(target)
    try:
        return link.execute(query).fetchall()
    finally:
        link.close()


def picture(target):
    """Everything in the warehouse apart from the log and the numbers that only join tables."""
    return ask(target, """SELECT booking_key, arrival_key, status_key, h.name, c.code, n.market_segment, n.distribution_channel, t.customer_type, t.deposit_type, status, lead_days, nights, guests, booked_cents, earned_cents
        FROM fact_booking JOIN dim_hotel h USING (hotel_key) JOIN dim_country c USING (country_key) JOIN dim_channel n USING (channel_key) JOIN dim_terms t USING (terms_key) ORDER BY 1"""), ask(target, "SELECT * FROM rejected_booking ORDER BY 1, 2")


def test_a_second_load_changes_nothing(table, write, tmp_path):
    source, target = write(table), tmp_path / "w.db"
    first = load(source, target)
    before = picture(target)
    assert load(source, target) == first and picture(target) == before
    assert first["rows_read"] == len(table) == first["rows_loaded"] + first["rows_rejected"]
    assert ask(target, "SELECT COUNT(*) FROM load_run") == [(2,)]


def test_month_by_month_equals_all_at_once(table, write, tmp_path):
    source, whole, parts = write(table), tmp_path / "whole.db", tmp_path / "parts.db"
    load(source, whole)
    for month in sorted({row[1] for row in read(source)}, reverse=True):
        load(source, parts, {month})
    assert picture(parts) == picture(whole)


def test_a_corrected_month_replaces_the_old_one(table, write, tmp_path):
    target = tmp_path / "w.db"
    load(write(table), target)
    month = [row for row in table if (row["arrival_date_year"], row["arrival_date_month"]) == ("2016", "March")]
    others = ask(target, "SELECT SUM(earned_cents) FROM fact_booking WHERE arrival_key / 100 <> 201603")
    load(write([{**row, "is_canceled": "1", "reservation_status": "Canceled"} for row in month], "fixed.csv"), target)
    assert ask(target, "SELECT COUNT(*), SUM(earned_cents) FROM fact_booking WHERE arrival_key / 100 = 201603") == [(len(month), 0)]
    assert ask(target, "SELECT SUM(earned_cents) FROM fact_booking WHERE arrival_key / 100 <> 201603") == others


def test_equal_looking_bookings_are_all_kept(table, write, tmp_path):
    row = next(row for row in table if row["reservation_status"] == "Check-Out" and float(row["adr"]) > 0)
    target = tmp_path / "w.db"
    assert load(write([row] * 5), target)["rows_loaded"] == 5
    assert ask(target, "SELECT COUNT(DISTINCT booking_key), COUNT(DISTINCT earned_cents) FROM fact_booking") == [(5, 1)]


def test_only_a_stay_earns_money(table, write, tmp_path):
    target = tmp_path / "w.db"
    load(write(table), target)
    assert ask(target, "SELECT SUM(earned_cents) FROM fact_booking WHERE status <> 'Check-Out'") == [(0,)]
    booked, earned = ask(target, "SELECT SUM(booked_cents), SUM(earned_cents) FROM fact_booking")[0]
    assert 0 < earned < booked


@pytest.mark.parametrize("change, reason", [({"adr": "-6.38"}, "negative daily rate"), ({"adults": "0", "children": "0", "babies": "0"}, "no guests"), ({"reservation_status": "Lost"}, "unknown status"), ({"is_canceled": "1", "reservation_status": "Check-Out"}, "status and cancelled flag disagree")])
def test_a_bad_booking_is_set_aside_with_its_reason(table, write, tmp_path, change, reason):
    target, good = tmp_path / "w.db", [row for row in table if row["adults"] != "0"]
    assert load(write([{**good[0], **change}] + good[1:]), target)["rows_rejected"] >= 1
    assert reason in {found for found, in ask(target, "SELECT reason FROM rejected_booking")}


def test_too_many_bad_rows_stop_the_load(table, write, tmp_path):
    target = tmp_path / "w.db"
    load(write(table), target)
    before = picture(target)
    with pytest.raises(CheckFailed, match="one row in a hundred"):
        load(write([{**row, "adr": "-1"} if i % 20 == 0 else row for i, row in enumerate(table)], "bad.csv"), target)
    assert picture(target) == before and ask(target, "SELECT COUNT(*) FROM load_run") == [(1,)]


@pytest.mark.parametrize("change", [{"arrival_date_month": "Juli"}, {"adr": "free"}, {"reservation_status_date": "31/12/2016"}])
def test_an_unreadable_line_is_named(table, write, tmp_path, change):
    target = tmp_path / "w.db"
    with pytest.raises(BadSource, match="Line 4 "):
        load(write(table[:2] + [{**table[2], **change}] + table[3:]), target)
    assert not ask(target, "SELECT name FROM sqlite_master")


def test_a_missing_column_is_named(table, write, tmp_path):
    with pytest.raises(BadSource, match="adr"):
        load(write([{name: value for name, value in row.items() if name != "adr"} for row in table]), tmp_path / "w.db")


def test_a_month_that_is_not_there_is_refused(table, write, tmp_path):
    with pytest.raises(CheckFailed, match="2031-01"):
        load(write(table), tmp_path / "w.db", {"2031-01"})


def test_dates_are_right(table, write, tmp_path):
    from datetime import date
    target = tmp_path / "w.db"
    load(write(table), target)
    for key, text, year, quarter, month, weekday, weekend in ask(target, "SELECT * FROM dim_date"):
        day = date.fromisoformat(text)
        assert (key, year, quarter, month, weekday, weekend) == (int(f"{day:%Y%m%d}"), day.year, (day.month + 2) // 3, day.month, day.isoweekday(), day.isoweekday() > 5)


def test_the_whole_file_and_the_numbers_in_the_readme(tmp_path):
    target = tmp_path / "w.db"
    answer = subprocess.run([sys.executable, "-m", "warehouse", "--file", str(target), "load"], cwd=ROOT, capture_output=True, text=True)
    assert answer.returncode == 0, answer.stderr
    loaded, booked, earned = ask(target, "SELECT COUNT(*), SUM(booked_cents) / 100, SUM(earned_cents) / 100 FROM fact_booking")[0]
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    for number in (loaded, booked, earned):
        assert f"{number:,}" in text
    assert re.search(r"119,390", text)
