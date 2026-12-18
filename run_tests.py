"""
Test runner for the simulated sensor-monitor firmware.
Runs the simulator on every test input, checks the output against the
expected result, and records PASS or FAIL for each test.

Usage:  python3 run_tests.py <simulator.py> <output name>
Example:
    python3 run_tests.py baseline/simulator_task02.py outputs/before-fix
    python3 run_tests.py simulator.py outputs/after-fix
Writes  <output name>-results.csv  (one row per test) and
        <output name>-log.txt      (the simulator's full output for every input file)
"""

import csv
import os
import re
import subprocess
import sys

PROJECT = os.path.dirname(os.path.abspath(__file__))
SYN = "inputs/synthetic/"
ALL_UNKNOWN = r"Final states: \{'voltage': 'UNKNOWN', 'current': 'UNKNOWN', 'temperature': 'UNKNOWN'\}"

# Each test: id, category, case, input file, expected result (in words),
# patterns that MUST appear in the output, patterns that must NOT appear,
# and which output lines to copy into the "observed" column.
TESTS = [
    # ---- Normal ----
    ("N1", "Normal", "Supplied practice data", "inputs/practice-data.csv",
     "24 readings: NORMAL 11, ALERT 13, FAULT 0, with no gap warnings or timeline errors",
     [r"Summary: 24 readings \| NORMAL 11, ALERT 13, FAULT 0"],
     [r"^WARNING", r"^ERROR"],
     r"^Summary|^WARNING|^ERROR"),

    # ---- Missing samples ----
    ("M1", "Missing sample", "Empty value field", SYN + "missing-value.csv",
     "SAMPLE-0101 voltage goes to FAULT: missing value (nothing filled in)",
     [r"^SAMPLE-0101\s+voltage\s+FAULT .*missing value"], [],
     r"^SAMPLE"),
    ("M2", "Missing sample", "Empty sensor field", SYN + "missing-sensor.csv",
     "SAMPLE-0102 is FAULT under (unknown sensor); every sensor stays UNKNOWN",
     [r"^SAMPLE-0102\s+\(unknown sensor\)\s+FAULT .*missing sensor", ALL_UNKNOWN], [],
     r"^SAMPLE|^Final"),
    ("M3", "Missing sample", "Empty file", SYN + "empty-file.csv",
     "NO READINGS (input is empty); every sensor stays UNKNOWN",
     [r"^NO READINGS: input is empty", ALL_UNKNOWN], [],
     r"^NO READINGS|^Final"),
    ("M4", "Missing sample", "Header only, no readings", SYN + "header-only.csv",
     "NO READINGS (header found but no readings)",
     [r"^NO READINGS: header found but no readings"], [],
     r"^NO READINGS"),
    ("M5", "Missing sample", "1 reading missing (2-hour jump)", SYN + "gap-1-missing.csv",
     "WARNING: gap before SAMPLE-0104 with 1 missed reading; readings still processed; no warning before SAMPLE-0105",
     [r"^WARNING .*gap before SAMPLE-0104: 1 missed reading", r"^SAMPLE-0104\s+current\s+NORMAL"],
     [r"^(WARNING|ERROR).*SAMPLE-0105"],
     r"^WARNING|^ERROR|^Summary"),
    ("M6", "Missing sample", "3 readings missing (4-hour jump)", SYN + "gap-3-missing.csv",
     "WARNING: gap before SAMPLE-0107 with 3 missed readings",
     [r"^WARNING .*gap before SAMPLE-0107: 3 missed readings"], [],
     r"^WARNING|^ERROR|^Summary"),
    ("M7", "Missing sample", "Timestamp repeats, then goes backwards", SYN + "timeline-broken.csv",
     "ERROR at SAMPLE-0110 (repeat) and SAMPLE-0111 (backwards); firmware resyncs, so SAMPLE-0112 gets no warning",
     [r"^ERROR .*SAMPLE-0110", r"^ERROR .*SAMPLE-0111"],
     [r"^(WARNING|ERROR).*SAMPLE-0109", r"^(WARNING|ERROR).*SAMPLE-0112"],
     r"^WARNING|^ERROR|^Summary"),

    # ---- Out of range (boundary value analysis) ----
    ("R1", "Out of range", "Temperature -41 C (just below min)", SYN + "boundary-temperature.csv",
     "FAULT: outside -40 to 125 C", [r"^SAMPLE-0201\s+temperature\s+FAULT .*value -41 C is outside"], [], r"^SAMPLE-0201"),
    ("R2", "Out of range", "Temperature -40 C (min)", SYN + "boundary-temperature.csv",
     "Valid: NORMAL (below 50 C threshold)", [r"^SAMPLE-0202\s+temperature\s+NORMAL"], [], r"^SAMPLE-0202"),
    ("R3", "Out of range", "Temperature 125 C (max)", SYN + "boundary-temperature.csv",
     "Valid: ALERT (above 50 C threshold)", [r"^SAMPLE-0203\s+temperature\s+ALERT"], [], r"^SAMPLE-0203"),
    ("R4", "Out of range", "Temperature 126 C (just above max)", SYN + "boundary-temperature.csv",
     "FAULT: outside -40 to 125 C", [r"^SAMPLE-0204\s+temperature\s+FAULT .*value 126 C is outside"], [], r"^SAMPLE-0204"),
    ("R5", "Out of range", "Voltage -1 V (just below min)", SYN + "boundary-voltage.csv",
     "FAULT: outside 0 to 100 V", [r"^SAMPLE-0205\s+voltage\s+FAULT .*value -1 V is outside"], [], r"^SAMPLE-0205"),
    ("R6", "Out of range", "Voltage 0 V (min)", SYN + "boundary-voltage.csv",
     "Valid: NORMAL", [r"^SAMPLE-0206\s+voltage\s+NORMAL"], [], r"^SAMPLE-0206"),
    ("R7", "Out of range", "Voltage 100 V (max)", SYN + "boundary-voltage.csv",
     "Valid: ALERT", [r"^SAMPLE-0207\s+voltage\s+ALERT"], [], r"^SAMPLE-0207"),
    ("R8", "Out of range", "Voltage 101 V (just above max)", SYN + "boundary-voltage.csv",
     "FAULT: outside 0 to 100 V", [r"^SAMPLE-0208\s+voltage\s+FAULT .*value 101 V is outside"], [], r"^SAMPLE-0208"),
    ("R9", "Out of range", "Current -1 mA (just below min)", SYN + "boundary-current.csv",
     "FAULT: outside 0 to 100 mA", [r"^SAMPLE-0209\s+current\s+FAULT .*value -1 mA is outside"], [], r"^SAMPLE-0209"),
    ("R10", "Out of range", "Current 0 mA (min)", SYN + "boundary-current.csv",
     "Valid: NORMAL", [r"^SAMPLE-0210\s+current\s+NORMAL"], [], r"^SAMPLE-0210"),
    ("R11", "Out of range", "Current 100 mA (max)", SYN + "boundary-current.csv",
     "Valid: ALERT", [r"^SAMPLE-0211\s+current\s+ALERT"], [], r"^SAMPLE-0211"),
    ("R12", "Out of range", "Current 101 mA (just above max)", SYN + "boundary-current.csv",
     "FAULT: outside 0 to 100 mA", [r"^SAMPLE-0212\s+current\s+FAULT .*value 101 mA is outside"], [], r"^SAMPLE-0212"),
    ("R13", "Out of range", "Threshold out of range (200 V)", SYN + "threshold-out-of-range.csv",
     "FAULT: threshold outside 0 to 100 V", [r"^SAMPLE-0213\s+voltage\s+FAULT .*threshold 200 V is outside"], [], r"^SAMPLE-0213"),
    ("R14", "Out of range", "Decimal value (42.5 V)", SYN + "decimal-value.csv",
     "FAULT: not a whole number", [r"^SAMPLE-0214\s+voltage\s+FAULT .*value '42.5' is not a whole number"], [], r"^SAMPLE-0214"),
]


def run_simulator(simulator, input_file):
    """Run the simulator on one input file and return everything it printed."""
    env = dict(os.environ, PYTHONPATH=PROJECT)  # so the simulator can always find checker.py
    result = subprocess.run([sys.executable, simulator, input_file], cwd=PROJECT, env=env,
                            capture_output=True, text=True)
    return result.stdout + result.stderr


def main():
    if len(sys.argv) != 3:
        print("Usage: python3 run_tests.py <simulator.py> <output name>")
        sys.exit(2)
    simulator, out_name = sys.argv[1], sys.argv[2]

    # Run the simulator once per input file
    outputs = {}
    for test in TESTS:
        input_file = test[3]
        if input_file not in outputs:
            outputs[input_file] = run_simulator(simulator, input_file)

    # Check every test against its expected result
    rows = []
    for test_id, category, case, input_file, expected, must, must_not, show in TESTS:
        output = outputs[input_file]
        ok = all(re.search(p, output, re.M) for p in must) and \
             not any(re.search(p, output, re.M) for p in must_not)
        observed = " | ".join(line.strip() for line in output.splitlines()
                              if re.search(show, line)) or "(no matching output)"
        rows.append({"test_id": test_id, "category": category, "test_case": case,
                     "input_file": input_file, "expected": expected,
                     "observed": observed, "pass_fail": "PASS" if ok else "FAIL"})

    # Save results
    with open(out_name + "-results.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    with open(out_name + "-log.txt", "w", encoding="utf-8") as f:
        f.write(f"Simulator under test: {simulator}\n")
        for input_file, output in outputs.items():
            f.write(f"\n===== {input_file} =====\n{output}")

    # Print the results table
    print(f"Simulator under test: {simulator}\n")
    for row in rows:
        print(f"{row['pass_fail']:<5} {row['test_id']:<4} {row['category']:<15} {row['test_case']}")
    passed = sum(row["pass_fail"] == "PASS" for row in rows)
    print(f"\n{passed} of {len(rows)} tests passed")
    print(f"Saved: {out_name}-results.csv and {out_name}-log.txt")
    sys.exit(0 if passed == len(rows) else 1)


if __name__ == "__main__":
    main()
