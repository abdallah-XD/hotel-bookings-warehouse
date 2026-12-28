"""python -m warehouse load | show"""
import argparse
import json
import sys
from contextlib import closing
from pathlib import Path

from .load import CheckFailed, connect, load
from .source import BadSource

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    parser = argparse.ArgumentParser(prog="warehouse", description="A star-schema warehouse of hotel bookings.")
    parser.add_argument("--file", type=Path, default=ROOT / "build" / "warehouse.db")
    commands = parser.add_subparsers(dest="command", required=True)
    loading = commands.add_parser("load", help="load all the months, or only some")
    loading.add_argument("--source", type=Path, default=ROOT / "data" / "hotel_bookings.csv.gz")
    loading.add_argument("--month", action="append", help="such as 2016-07; can be repeated")
    showing = commands.add_parser("show", help="print a view")
    showing.add_argument("view", choices=["revenue_by_month", "revenue_by_channel", "load_run"])
    args = parser.parse_args()
    if args.command == "load":
        try:
            print(json.dumps(load(args.source, args.file, set(args.month) if args.month else None)))
        except (BadSource, CheckFailed, OSError) as error:
            print(f"Nothing was loaded. {error}", file=sys.stderr)
            return 1
        return 0
    if not args.file.exists():
        print("There is no warehouse yet. Run the load first.", file=sys.stderr)
        return 1
    with closing(connect(args.file)) as link:
        answer = link.execute(f"SELECT * FROM {args.view}")
        rows = [[column[0] for column in answer.description]] + [[f"{value:,.0f}" if isinstance(value, float) and abs(value) >= 1000 else str(value) for value in row] for row in answer]
    widths = [max(map(len, column)) for column in zip(*rows)]
    print("\n".join("  ".join(value.rjust(width) for value, width in zip(row, widths)) for row in rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
