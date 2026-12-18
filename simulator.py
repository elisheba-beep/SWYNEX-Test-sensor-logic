"""
Simulated sensor-monitor firmware.
Reads sensor readings one at a time from a CSV file (the "simulated read"),
validates each one against the Task 1 interface spec, and runs the
threshold state logic for each sensor.

States:  UNKNOWN (not read yet), NORMAL, ALERT, FAULT
Task 3:  checks the interval before each reading; logs a WARNING for missed
         readings and an ERROR for a broken timeline, then resyncs.
         Missing readings are never filled in.
Usage:   python3 simulator.py inputs/practice-data.csv
"""

import csv
import sys
from datetime import datetime, timedelta

# Reuse the validation rules from Task 1
from checker import check_record, REQUIRED_FIELDS, SENSOR_RANGES

# Task 3: readings are expected exactly once an hour (documented assumption)
EXPECTED_INTERVAL = timedelta(hours=1)


def read_sensor(path):
    """Simulated read: hand back one reading at a time, like polling a sensor."""
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)

        # Rule: the file must have a header with all six fields
        if reader.fieldnames is None:
            raise ValueError("input is empty (no header, no readings)")
        missing = [name for name in REQUIRED_FIELDS if name not in reader.fieldnames]
        if missing:
            raise ValueError(f"header is missing {', '.join(missing)}")

        for row in reader:
            yield row


def decide_state(value, threshold):
    """Threshold state logic: at or above the threshold counts as ALERT."""
    if value >= threshold:
        return "ALERT"
    return "NORMAL"


def parse_time(text):
    """Return the reading's time, or None if the timestamp is missing or invalid."""
    try:
        return datetime.strptime(text or "", "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return None


def check_interval(previous, current, sample_id):
    """Interval check before each reading. Returns (missed readings, timeline error?)."""
    if previous is None or current is None:
        return 0, False  # first reading, or bad timestamp (validation will FAULT it)
    gap = current - previous
    if gap <= timedelta(0):
        print(f"ERROR     broken timeline before {sample_id}: {current:%Y-%m-%dT%H:%M:%SZ} "
              f"is not after {previous:%Y-%m-%dT%H:%M:%SZ}; resyncing from this reading")
        return 0, True
    missed = int(gap // EXPECTED_INTERVAL) - 1
    if missed > 0:
        word = "reading" if missed == 1 else "readings"
        print(f"WARNING   gap before {sample_id}: {missed} missed {word} "
              f"({previous:%H:%M} -> {current:%H:%M}); nothing filled in")
    if gap % EXPECTED_INTERVAL != timedelta(0):
        print(f"WARNING   irregular interval before {sample_id}: {gap} (expected {EXPECTED_INTERVAL})")
    return max(missed, 0), False


def main():
    if len(sys.argv) != 2:
        print("Usage: python3 simulator.py <file.csv>")
        sys.exit(2)
    path = sys.argv[1]
    print(f"Simulating firmware on: {path}")

    # Each sensor keeps its own state, starting as UNKNOWN
    states = {sensor: "UNKNOWN" for sensor in SENSOR_RANGES}
    seen_ids = set()
    counts = {"NORMAL": 0, "ALERT": 0, "FAULT": 0}
    changes = 0
    readings = 0
    last_time = None
    missed_total = 0
    timeline_errors = 0

    try:
        # The firmware loop: check interval -> read -> validate -> decide state -> log
        for row in read_sensor(path):
            readings += 1
            sample_id = row.get("sample_id") or "(no id)"
            sensor = row.get("sensor") or ""

            # Task 3: interval check before each reading
            this_time = parse_time(row.get("timestamp"))
            missed, broken = check_interval(last_time, this_time, sample_id)
            missed_total += missed
            timeline_errors += broken
            if this_time is not None:
                last_time = this_time  # resync: this reading becomes the new baseline

            problems = check_record(row, seen_ids)

            # Invalid reading -> FAULT (logged, never used for the threshold decision)
            if problems:
                new_state = "FAULT"
                detail = "; ".join(problems)
            else:
                value = int(row["value"])
                threshold = int(row["threshold"])
                unit = SENSOR_RANGES[sensor][2]
                new_state = decide_state(value, threshold)
                detail = f"value {value} {unit} vs threshold {threshold} {unit}"
            counts[new_state] += 1

            # A FAULT with no valid sensor name can't be attached to a sensor's state
            if sensor in states:
                old_state = states[sensor]
                states[sensor] = new_state
                changed = old_state != new_state
                label = sensor
            else:
                changed = False
                label = "(unknown sensor)"

            line = (f"{sample_id}  {label:<16} {new_state:<6}  "
                    f"(csv status: {row.get('status') or '-'})  {detail}")
            if changed:
                line += f"  <- CHANGED {old_state} -> {new_state}"
                changes += 1
            print(line)

    except ValueError as error:
        print(f"NO READINGS: {error}")
        print(f"Final states: {states}")
        sys.exit(1)

    if readings == 0:
        print("NO READINGS: header found but no readings")
        print(f"Final states: {states}")
        sys.exit(1)

    print(f"Summary: {readings} readings | NORMAL {counts['NORMAL']}, "
          f"ALERT {counts['ALERT']}, FAULT {counts['FAULT']} | {changes} state changes | "
          f"{missed_total} missed readings, {timeline_errors} timeline errors")
    print(f"Final states: {states}")


if __name__ == "__main__":
    main()
