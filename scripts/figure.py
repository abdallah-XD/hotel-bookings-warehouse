"""Draws docs/revenue.png from the warehouse. Needs matplotlib, which the pipeline itself does not."""
import sqlite3
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
rows = sqlite3.connect(ROOT / "build" / "warehouse.db").execute("SELECT year, month, SUM(earned) / 1e6, SUM(lost) / 1e6 FROM revenue_by_month GROUP BY year, month ORDER BY year, month").fetchall()
names = [f"{'JFMAMJJASOND'[month - 1]}{f'{chr(10)}{year}' if month == 1 or i == 0 else ''}" for i, (year, month, _, _) in enumerate(rows)]
earned, lost = [row[2] for row in rows], [row[3] for row in rows]
fig, axis = plt.subplots(figsize=(9, 4.4), dpi=150)
axis.bar(range(len(rows)), earned, 0.72, color="#1579e6", label="Earned: the guest stayed")
axis.bar(range(len(rows)), lost, 0.72, bottom=earned, color="#f0a27a", edgecolor="white", linewidth=1.2, label="Booked, then cancelled or no-show")
axis.set_xticks(range(len(rows)), names)
axis.set_ylabel("Million euros")
axis.set_title("Two fifths of the booked money never arrived", loc="left", fontweight="bold")
axis.spines[["top", "right"]].set_visible(False)
axis.grid(axis="y", alpha=0.18)
axis.set_axisbelow(True)
axis.legend(frameon=False, loc="upper left")
fig.tight_layout()
fig.savefig(ROOT / "docs" / "revenue.png")
