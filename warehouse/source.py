"""Reads the raw file. It only gives types and names to what is there; every decision about the data is made later, in SQL."""
import csv
import gzip
import hashlib
from collections import Counter
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

MONTHS = {name: number for number, name in enumerate("January February March April May June July August September October November December".split(), 1)}
MISSING = {"", "NA", "NULL", "Undefined"}
COLUMNS = {
    "hotel", "is_canceled", "lead_time", "arrival_date_year", "arrival_date_month", "arrival_date_day_of_month", "stays_in_weekend_nights", "stays_in_week_nights",
    "adults", "children", "babies", "country", "market_segment", "distribution_channel", "deposit_type", "adr", "customer_type", "reservation_status", "reservation_status_date",
}
STAGE = ("booking_key", "arrival_month", "arrival_date", "status_date", "hotel", "country", "market_segment", "distribution_channel", "customer_type", "deposit_type",
         "status", "is_canceled", "lead_days", "nights", "adults", "children", "babies", "rate_cents", "raw")


class BadSource(ValueError):
    """The file is not the one the pipeline was built for."""


def fingerprint(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _known(value: str) -> str:
    return "Unknown" if value in MISSING else value


def _count(value: str) -> int:
    return 0 if value in MISSING else int(float(value))


def read(path: Path):
    """Yields one tuple for each booking, in the order of STAGE.

    The file has no booking number, and 31,994 of its rows look exactly like an earlier row, often rooms of one group. The dataset describes every row as
    one booking, so the key is made of the content of the row and how many times that content has been seen: the same file always gives the same keys, and no booking is lost.
    """
    opened = gzip.open(path, "rt", encoding="utf-8", newline="") if str(path).endswith(".gz") else open(path, encoding="utf-8", newline="")
    with opened as file:
        rows = csv.DictReader(file)
        if lacking := COLUMNS - set(rows.fieldnames or ()):
            raise BadSource(f"These columns are missing: {', '.join(sorted(lacking))}")
        seen = Counter()
        for number, row in enumerate(rows, 2):
            raw = "|".join(row[name] or "" for name in rows.fieldnames)
            seen[raw] += 1
            try:
                arrival = date(int(row["arrival_date_year"]), MONTHS[row["arrival_date_month"]], int(row["arrival_date_day_of_month"]))
                yield (
                    hashlib.sha256(f"{raw}#{seen[raw]}".encode()).hexdigest()[:20], f"{arrival:%Y-%m}", arrival.isoformat(), date.fromisoformat(row["reservation_status_date"]).isoformat(),
                    row["hotel"], _known(row["country"]), _known(row["market_segment"]), _known(row["distribution_channel"]), _known(row["customer_type"]), _known(row["deposit_type"]),
                    row["reservation_status"], int(row["is_canceled"]), int(row["lead_time"]), int(row["stays_in_weekend_nights"]) + int(row["stays_in_week_nights"]),
                    _count(row["adults"]), _count(row["children"]), _count(row["babies"]), int((Decimal(row["adr"]) * 100).quantize(Decimal(1), ROUND_HALF_UP)), raw,
                )
            except (KeyError, ValueError, ArithmeticError, TypeError) as error:
                raise BadSource(f"Line {number} cannot be read: {error!r}") from error
