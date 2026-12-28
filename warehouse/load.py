"""Loads months of bookings. A load happens completely or not at all."""
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from .source import STAGE, fingerprint, read

SQL = Path(__file__).with_name("sql")


class CheckFailed(RuntimeError):
    """The new data broke a rule, so the warehouse was left as it was."""


def _statements(name: str) -> list[tuple[str, str]]:
    """The statements of a file, each with the comment written above it."""
    result = []
    for part in re.split(r";[^\S\n]*(?:--[^\n]*)?\n", (SQL / name).read_text(encoding="utf-8") + "\n"):
        notes = re.findall(r"^-- ?(.*)$", part, flags=re.M)
        if re.sub(r"^--.*$", "", part, flags=re.M).strip():
            result.append((notes[-1] if notes else "", part))
    return result


def connect(path) -> sqlite3.Connection:
    link = sqlite3.connect(path, isolation_level=None)
    link.execute("PRAGMA foreign_keys = ON")
    return link


def load(source: Path, target: Path, months: set[str] | None = None) -> dict:
    """Puts the bookings that arrive in these months (`2016-07`), or all of them, into the warehouse."""
    source, target = Path(source), Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with closing(connect(target)) as link:
        link.execute("CREATE TEMP TABLE stage (" + ", ".join(f"{name} {'INTEGER' if name in STAGE[11:18] else 'TEXT'} NOT NULL" for name in STAGE) + ")")
        link.execute("BEGIN")
        link.executemany(f"INSERT INTO stage VALUES ({', '.join('?' * len(STAGE))})", (row for row in read(source) if months is None or row[1] in months))
        link.execute("CREATE UNIQUE INDEX temp.stage_key ON stage (booking_key)")
        link.execute("COMMIT")
        found = {month for month, in link.execute("SELECT DISTINCT arrival_month FROM stage")}
        if lacking := (months or set()) - found or (not found and {"any month"}):
            raise CheckFailed(f"The file holds no bookings for {', '.join(sorted(lacking))}")

        link.execute("BEGIN IMMEDIATE")
        try:
            for name in ("1_tables.sql", "2_load.sql"):
                for _, statement in _statements(name):
                    link.execute(statement)
            for rule, query in _statements("3_checks.sql"):
                if wrong := link.execute(query).fetchone()[0]:
                    raise CheckFailed(f"Rule broken: {rule} ({wrong})")
            for _, statement in _statements("4_views.sql"):
                link.execute(statement)
            count = lambda query: link.execute(query).fetchone()[0]
            result = {
                "months": len(found), "rows_read": count("SELECT COUNT(*) FROM stage"),
                "rows_loaded": count("SELECT COUNT(*) FROM fact_booking WHERE booking_key IN (SELECT booking_key FROM stage)"),
                "rows_rejected": count("SELECT COUNT(DISTINCT booking_key) FROM rejected_booking WHERE booking_key IN (SELECT booking_key FROM stage)"),
            }
            link.execute("INSERT INTO load_run (started_at, source, source_sha256, months, rows_read, rows_loaded, rows_rejected) VALUES (?, ?, ?, ?, ?, ?, ?)",
                         (started, source.name, fingerprint(source), ",".join(sorted(found)), result["rows_read"], result["rows_loaded"], result["rows_rejected"]))
            link.execute("COMMIT")
        except BaseException:
            link.execute("ROLLBACK")
            raise
    return result
