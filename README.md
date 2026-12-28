<p align="center">
  <img src="docs/banner.webp" alt="Hotel Bookings Warehouse: 119,390 raw bookings, 26.0 million euros really earned, a 32% overcount found and fixed" width="100%">
</p>

<h1 align="center">Hotel bookings warehouse</h1>

<p align="center">
  Turns 119,390 raw hotel bookings into a star-schema warehouse that can be loaded again and again<br>without changing the answer, and that refuses data that breaks its rules.
</p>

<p align="center">
  <a href="https://github.com/abdallah-XD/hotel-bookings-warehouse/actions/workflows/tests.yml"><img src="https://github.com/abdallah-XD/hotel-bookings-warehouse/actions/workflows/tests.yml/badge.svg" alt="Tests"></a>
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white" alt="SQLite">
  <img src="https://img.shields.io/badge/Licence-MIT-6E7781" alt="MIT licence">
</p>

<p align="center">
  <a href="#why-it-exists">Why it exists</a> ·
  <a href="#run-it">Run it</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#tests">Tests</a> ·
  <a href="#limits">Limits</a>
</p>

![Money booked and money earned for each month](docs/revenue.png)

## Why it exists

It started from a team pipeline built with Airflow, HDFS, Spark and Snowflake. Checking its output against the raw file showed that the revenue was wrong, for three reasons:

| | Team pipeline | This warehouse |
|---|---|---|
| Cancelled bookings | Counted as revenue | Kept apart: money booked and money earned are two columns |
| Rows that look the same | Deleted, 31,994 of them in the raw file | Kept. The dataset describes every row as one booking, and a group often books several equal rooms |
| Source file | One that was already processed, with 86,940 rows | The raw file, with 119,390 rows |
| **Revenue** | **€34.36 million** | **€25,986,976 earned** out of €42,714,213 booked |

The old figure was 32% too high.

## Run it

Python 3.11 or later, and nothing to install.

```bash
python -m warehouse load                    # all 26 months, about 7 seconds
python -m warehouse load --month 2016-07    # one month again
python -m warehouse show revenue_by_channel
```

```
market_segment  bookings  lost_percent      booked      earned
        Direct     12582          15.4   5,091,252   4,097,842
        Groups     19790          61.1   4,669,674   1,869,130
     Online TA     56408          36.8  23,934,785  13,707,139
```

The warehouse is one SQLite file in `build/`, so any SQL tool can open it.

## How it works

```mermaid
flowchart TB
  A[Raw CSV] --> B[stage]
  B -->|bad rows, with the reason| R[(rejected_booking)]
  B --> D[(dim_date · dim_hotel<br>dim_country · dim_channel<br>dim_terms)]
  B --> F[(fact_booking)]
  D --> C{Five checks}
  F --> C
  C -->|all pass| V[Views, then commit]
  C -->|one fails| U[Everything is undone]
```

- **Keys that never change.** A booking's key is made of its content and how many times that content has appeared, so the same file always gives the same keys.
- **Loads can be repeated.** A load replaces the months it brings, inside one transaction. Loading month by month gives exactly the same warehouse as loading everything at once.
- **Money is stored in whole cents**, and the total has to match the source to the cent.
- **Nothing disappears.** 119,209 bookings are loaded, and 181 are set aside with their reason: 180 without guests, and one with a negative rate.
- **Every load is written down** in `load_run`, with the fingerprint of its file.

The rules are plain SQL, in [`warehouse/sql`](warehouse/sql).

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

They cover repeated loads, a month corrected later, equal-looking bookings, damaged files, and a bad load that has to leave the warehouse as it was.

## Limits

- Revenue is the daily rate times the nights. The file does not hold meals, extras, or the deposits kept from cancelled guests.
- SQLite suits this size and one writer at a time. The SQL is close to standard, but it has not been run on Snowflake or Spark.

## Credits

The team pipeline is at [The-lucky-Survivor/Big-Data](https://github.com/The-lucky-Survivor/Big-Data). This warehouse was written from zero by [Abdallah El-Mallah](https://github.com/abdallah-XD).

The bookings come from Antonio, de Almeida and Nunes, *Hotel booking demand datasets*, Data in Brief 22 (2019), under CC BY 4.0. The code is under the MIT licence.
