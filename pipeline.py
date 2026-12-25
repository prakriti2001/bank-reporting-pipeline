"""Validate an eligible bank-quarter export and publish a Power BI fact table."""
import argparse
import calendar
import csv
import os
from datetime import date, timedelta
from pathlib import Path
from tempfile import NamedTemporaryFile

OUTPUT_COLUMNS = ["bank_id", "report_date", "report_year", "report_quarter", "failure_365"]


def validate(source, bank_col, date_col, label_col, cutoff):
    seen = set()
    records = []
    with source.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        missing = {bank_col, date_col, label_col} - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Missing input columns: {', '.join(sorted(missing))}")
        for line, row in enumerate(reader, start=2):
            try:
                bank = (row[bank_col] or "").strip()
                raw_date = (row[date_col] or "").strip()
                label = (row[label_col] or "").strip()
                report_date = date.fromisoformat(raw_date)
                if not bank or raw_date != report_date.isoformat() or label not in {"0", "1"}:
                    raise ValueError("Expected bank ID, ISO date and a binary outcome (0 or 1)")
                month = report_date.month
                if month % 3 or report_date.day != calendar.monthrange(report_date.year, month)[1]:
                    raise ValueError("Expected a calendar quarter-end report date")
                if report_date + timedelta(days=365) > cutoff:
                    raise ValueError("Report lacks 365 calendar days before the outcome cutoff")
                key = bank, report_date
                if key in seen:
                    raise ValueError("Duplicate bank-quarter")
            except ValueError as error:
                raise ValueError(f"CSV line {line}: {error}") from error
            seen.add(key)
            records.append((bank, report_date.isoformat(), report_date.year, month // 3, int(label)))
    if not records:
        raise ValueError("Input has no bank-quarter records")
    return sorted(records, key=lambda record: (record[1], record[0]))


def publish(records, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", newline="",
                                dir=target.parent, delete=False) as stream:
            temporary = Path(stream.name)
            writer = csv.writer(stream)
            writer.writerow(OUTPUT_COLUMNS)
            writer.writerows(records)
        os.replace(temporary, target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--cutoff", required=True, type=date.fromisoformat)
    parser.add_argument("--output", type=Path, default=Path("output/bank_quarters.csv"))
    parser.add_argument("--bank-column", default="bank_id")
    parser.add_argument("--date-column", default="report_date")
    parser.add_argument("--label-column", default="failure_365")
    args = parser.parse_args()
    try:
        if args.output.resolve() == args.source.resolve():
            raise ValueError("Source and output must be different files")
        records = validate(args.source, args.bank_column, args.date_column, args.label_column, args.cutoff)
        publish(records, args.output)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Refresh failed: {error}\n")
    print(f"Published {len(records):,} eligible reports and {sum(row[-1] for row in records):,} positive reports to {args.output}")


if __name__ == "__main__":
    main()
