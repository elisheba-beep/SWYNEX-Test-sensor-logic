"""
Virtual sensor interface checker.
Checks every record in a CSV file against the rules in interface-spec.md
and prints VALID or REJECTED (with the reason) for each one.

Usage:  python checker.py inputs/practice-data.csv
"""

import csv
import re
import sys
from datetime import datetime

# ---- Rules from interface-spec.md ----
REQUIRED_FIELDS = ["sample_id", "timestamp", "sensor", "value", "threshold", "status"]

SENSOR_RANGES = {            # sensor: (min, max, unit)
    "voltage": (0, 100, "V"),
    "current": (0, 100, "mA"),
    "temperature": (-40, 125, "C"),
}

ALLOWED_STATUS = ["open", "pending", "closed"]

SAMPLE_ID_PATTERN = r"SAMPLE-\d{4}"


def check_record(row, seen_ids):
    """Return a list of problems with one record. Empty list = valid."""
    problems = []

    # Rule: every field is required and must not be empty
    for field in REQUIRED_FIELDS:
        if (row.get(field) or "").strip() == "":
            problems.append(f"missing {field}")
    if problems:
        return problems  # can't check the other rules without all fields

    # Rule: sample_id is SAMPLE- + 4 digits, and unique
    sample_id = row["sample_id"]
    if not re.fullmatch(SAMPLE_ID_PATTERN, sample_id) or sample_id == "SAMPLE-0000":
        problems.append(f"sample_id '{sample_id}' is not SAMPLE-0001 to SAMPLE-9999")
    if sample_id in seen_ids:
        problems.append(f"sample_id '{sample_id}' is a duplicate")
    seen_ids.add(sample_id)

    # Rule: timestamp is ISO 8601 UTC and a real date/time
    try:
        datetime.strptime(row["timestamp"], "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        problems.append(f"timestamp '{row['timestamp']}' is not a valid YYYY-MM-DDTHH:MM:SSZ date/time")

    # Rule: sensor is one of the three (lowercase, exact)
    sensor = row["sensor"]
    if sensor not in SENSOR_RANGES:
        problems.append(f"sensor '{sensor}' is not voltage, current or temperature")

    # Rule: value and threshold are whole numbers within the sensor's range
    for field in ["value", "threshold"]:
        text = row[field]
        if not re.fullmatch(r"-?\d+", text):
            problems.append(f"{field} '{text}' is not a whole number")
        elif sensor in SENSOR_RANGES:
            low, high, unit = SENSOR_RANGES[sensor]
            number = int(text)
            if not (low <= number <= high):
                problems.append(f"{field} {number} {unit} is outside {sensor} range {low} to {high} {unit}")

    # Rule: status is one of the three (lowercase, exact)
    if row["status"] not in ALLOWED_STATUS:
        problems.append(f"status '{row['status']}' is not open, pending or closed")

    return problems


def main():
    if len(sys.argv) != 2:
        print("Usage: python checker.py <file.csv>")
        sys.exit(2)
    path = sys.argv[1]
    print(f"Checking: {path}")

    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)

        # Rule: the file must have a header with all six fields
        if reader.fieldnames is None:
            print("REJECTED FILE: file is empty (no header, no records)")
            sys.exit(1)
        missing = [name for name in REQUIRED_FIELDS if name not in reader.fieldnames]
        if missing:
            print(f"REJECTED FILE: header is missing {', '.join(missing)}")
            sys.exit(1)

        rows = list(reader)

    if not rows:
        print("REJECTED FILE: header found but no records")
        sys.exit(1)

    seen_ids = set()
    valid = 0
    for row in rows:
        problems = check_record(row, seen_ids)
        label = row.get("sample_id") or "(no id)"
        if problems:
            print(f"REJECTED  {label}: {'; '.join(problems)}")
        else:
            print(f"VALID     {label}")
            valid += 1

    print(f"Summary: {valid} valid, {len(rows) - valid} rejected, {len(rows)} total")
    sys.exit(0 if valid == len(rows) else 1)


if __name__ == "__main__":
    main()
