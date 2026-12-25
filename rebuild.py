"""Rebuild the reporting table from the original financial and closure snapshots."""
import argparse
import csv
import json
import math
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from pipeline import publish, validate

HORIZON = timedelta(days=365)
ROOT = Path(__file__).resolve().parent


def load_closures(path):
    closes = {}
    with path.open(encoding="latin1", newline="") as stream:
        for raw_row in csv.DictReader(stream):
            row = {key.strip(): value for key, value in raw_row.items()}
            bank = int(row["Cert"])
            if bank in closes:
                raise ValueError(f"Duplicate certificate in closure list: {bank}")
            closes[bank] = datetime.strptime(row["Closing Date"].strip(), "%d-%b-%y").date()
    if not closes:
        raise ValueError("Closure list is empty")
    return closes


def number(value):
    value = value.strip()
    return float(value) if value else math.nan


def build(financials, closure_file):
    closes = load_closures(closure_file)
    cutoff = max(closes.values())
    last_by_bank = {}
    seen = set()
    eligible = []
    annual_reports = Counter()
    annual_positives = Counter()
    audit = Counter({key: 0 for key in (
        "source_rows", "duplicate_keys", "missing_equity", "nonpositive_equity",
        "incomplete_calendar", "preliminary_positive",
    )})
    with financials.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            day = date.fromisoformat(row["REPDTE"])
            if not 2010 <= day.year <= 2025:
                continue
            bank = int(row["CERT"])
            key = bank, day
            if key in seen:
                raise ValueError(f"Duplicate financial report: {bank}, {day}")
            seen.add(key)
            last_by_bank[bank] = max(last_by_bank.get(bank, day), day)
            closure = closes.get(bank)
            days = (closure - day).days if closure else None
            label = int(days is not None and 1 <= days <= HORIZON.days)
            assets, equity, roa = (number(row[field]) for field in ("ASSET", "EQTOT", "ROA"))
            complete = day + HORIZON <= cutoff
            audit["source_rows"] += 1
            audit["missing_equity"] += math.isnan(equity)
            audit["nonpositive_equity"] += equity <= 0
            audit["incomplete_calendar"] += not complete
            audit["preliminary_positive"] += label
            if complete and (days is None or days > 0) and assets > 0 and not math.isnan(equity) and not math.isnan(roa):
                eligible.append((bank, day, label))
                annual_reports[day.year] += 1
                annual_positives[day.year] += label
    if not eligible:
        raise ValueError("No eligible records")
    last_source_day = max(last_by_bank.values())
    audit.update(
        source_banks=len(last_by_bank),
        cohort_rows=len(eligible),
        cohort_positive=sum(annual_positives.values()),
        cohort_banks=len({bank for bank, _, _ in eligible}),
        uncertain_exit_proxy_rows=sum(
            not label and last_by_bank[bank] < min(day + HORIZON, last_source_day)
            for bank, day, label in eligible
        ),
    )
    return eligible, cutoff, dict(audit), annual_reports, annual_positives


def reconcile(audit, counts, positives, audit_path, annual_path):
    with audit_path.open(newline="", encoding="utf-8-sig") as stream:
        reference = next(csv.DictReader(stream))
    for key, value in reference.items():
        if audit[key] != int(value):
            raise ValueError(f"Audit mismatch for {key}: {audit[key]} vs {value}")
    baseline = sum(positives[y] for y in range(2010, 2018)) / sum(counts[y] for y in range(2010, 2018))
    with annual_path.open(newline="", encoding="utf-8-sig") as stream:
        for row in csv.DictReader(stream):
            year = int(row["year"])
            if (counts[year] != int(row["count"]) or positives[year] != int(row["sum"])
                    or not math.isclose(counts[year] * baseline, float(row["expected"]), rel_tol=1e-12)):
                raise ValueError(f"Annual reconciliation failed for {year}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "data")
    parser.add_argument("--output", type=Path, default=ROOT / "output" / "bank_quarters.csv")
    parser.add_argument("--reconcile", action="store_true", help="Compare to the original snapshot audit and annual counts")
    args = parser.parse_args()
    eligible, cutoff, audit, counts, positives = build(
        args.data / "FDIC_Financials_2010_2025.csv", args.data / "download-data.csv"
    )
    if args.reconcile:
        reconcile(audit, counts, positives, args.data / "audit.csv", args.data / "annual_counts.csv")
    with TemporaryDirectory() as temporary:
        source = Path(temporary) / "eligible.csv"
        with source.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(["CERT", "REPDTE", "y"])
            writer.writerows(eligible)
        records = validate(source, "CERT", "REPDTE", "y", cutoff)
    publish(records, args.output)
    print(json.dumps({
        "cutoff": cutoff.isoformat(), "latest_eligible_quarter": records[-1][1],
        "audit": audit, "train_2010_2017": sum(counts[y] for y in range(2010, 2018)),
        "holdout_2019_2025": sum(counts[y] for y in range(2019, 2026)),
        "holdout_positive_reports": sum(positives[y] for y in range(2019, 2026)),
        "annual_2019_2024_positive_reports": sum(positives[y] for y in range(2019, 2025)),
        "annual_2019_2024_reports": sum(counts[y] for y in range(2019, 2025)),
        "reconciled": args.reconcile,
    }, indent=2))


if __name__ == "__main__":
    main()
