"""
Simulated sensor-monitor firmware.
Reads sensor readings one at a time from a CSV file (the "simulated read"),
validates each one against the Task 1 interface spec, and runs the
threshold state logic for each sensor.

States:  UNKNOWN (not read yet), NORMAL, ALERT, FAULT
Usage:   python3 simulator.py inputs/practice-data.csv
"""

import csv
import sys

# Reuse the validation rules from Task 1
from checker import check_record, REQUIRED_FIELDS, SENSOR_RANGES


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

    try:
        # The firmware loop: read -> validate -> decide state -> log
        for row in read_sensor(path):
            readings += 1
            sample_id = row.get("sample_id") or "(no id)"
            sensor = row.get("sensor") or ""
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
          f"ALERT {counts['ALERT']}, FAULT {counts['FAULT']} | {changes} state changes")
    print(f"Final states: {states}")


if __name__ == "__main__":
    main()
