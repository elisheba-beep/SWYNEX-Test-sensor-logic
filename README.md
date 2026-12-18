# Task 03: Test Sensor Logic

Swynex Embedded Systems Internship, Curriculum V2, simulated sensor monitor project.

**Goal:** test the sensor logic against **missing samples** and **out-of-range values**, record the results, and fix what the tests reveal.

This builds on Task 01 (Define interfaces: units and validation rules) and Task 02 (Simulate firmware: the read → validate → decide state → log loop).

> All data in this submission is **synthetic practice data** supplied by Swynex or created for testing. It contains no real records, credentials or personal information.

## Result in one line

The test suite has 22 tests. The Task 02 simulator passed **19 of 22**: it could not detect readings that never arrived. After adding an interval check, the fixed simulator passes **22 of 22**.

## Folder contents

```
SWYNEX-Test-sensor-logic/
├── README.md                    This report
├── run_tests.py                 Test runner: runs all 22 tests and records PASS/FAIL
├── simulator.py                 Simulator with the Task 03 fix (interval check)
├── checker.py                   Validation rules from Task 01 (unchanged)
├── baseline/
│   └── simulator_task02.py      Task 02 simulator, unchanged, kept for the "before" run
├── inputs/
│   ├── practice-data.csv        Original supplied input (unchanged)
│   ├── data-dictionary.csv      Original supplied field list (unchanged)
│   └── synthetic/               12 synthetic test inputs created for Task 03
└── outputs/
    ├── before-fix-results.csv   Test results: Task 02 simulator (main deliverable)
    ├── before-fix-log.txt       Full simulator output for every input, before the fix
    ├── before-fix.png           Screenshot of the before-fix run
    ├── after-fix-results.csv    Test results: fixed simulator (main deliverable)
    ├── after-fix-log.txt        Full simulator output for every input, after the fix
    ├── after-fix.png            Screenshot of the after-fix run
    └── validation-template.csv  Completed validation table (T01 to T04)
```

## Tools and setup

- macOS, zsh terminal (in VS Code)
- Python 3.9.6, standard library only. Nothing needs to be installed.
- `checker.py` must be in the main folder, because both simulators import their validation rules from it.

## How to reproduce

From the `SWYNEX-Test-sensor-logic` folder:

```
python3 run_tests.py baseline/simulator_task02.py outputs/before-fix
python3 run_tests.py simulator.py outputs/after-fix
```

Expected: the first run ends with **19 of 22 tests passed**, the second with **22 of 22 tests passed**. Each run writes a `-results.csv` (one row per test: expected, observed, PASS/FAIL) and a `-log.txt` (the simulator's full output for every input file).

## How the tests work

`run_tests.py` holds the list of 22 tests. For each one it records the input file, the expected result in words, the output lines that **must** appear and the lines that **must not** appear. It runs the chosen simulator once on each input file, checks every test against the output, and marks it PASS only if every required line is there and no forbidden line is. The "observed" column copies the actual output lines, so each result can be checked by eye.

## Test cases

### Normal
| ID | Input | Expected |
|---|---|---|
| N1 | practice-data.csv | 24 readings: NORMAL 11, ALERT 13, FAULT 0, no gap warnings or timeline errors |

### Missing samples

"Missing sample" is tested in two senses: a reading that arrives with an empty field, and a reading that **never arrives at all**.

| ID | Input (synthetic) | Expected |
|---|---|---|
| M1 | missing-value.csv | Empty value → FAULT: missing value |
| M2 | missing-sensor.csv | Empty sensor → FAULT under "(unknown sensor)"; all sensors stay UNKNOWN |
| M3 | empty-file.csv | NO READINGS (input is empty) |
| M4 | header-only.csv | NO READINGS (header but no readings) |
| M5 | gap-1-missing.csv | 08:00 → 10:00: WARNING, 1 missed reading |
| M6 | gap-3-missing.csv | 08:00 → 12:00: WARNING, 3 missed readings |
| M7 | timeline-broken.csv | Repeated 09:00 and backwards 08:00: ERROR twice, then resync (no warning on the next reading) |

### Out of range (boundary value analysis)

Each range is tested at its limits and one unit outside them, since off-by-one mistakes (`>` instead of `>=`) only show up at the edges.

| ID | Value | Expected | ID | Value | Expected |
|---|---|---|---|---|---|
| R1 | -41 °C | FAULT | R7 | 100 V | Valid (ALERT) |
| R2 | -40 °C | Valid (NORMAL) | R8 | 101 V | FAULT |
| R3 | 125 °C | Valid (ALERT) | R9 | -1 mA | FAULT |
| R4 | 126 °C | FAULT | R10 | 0 mA | Valid (NORMAL) |
| R5 | -1 V | FAULT | R11 | 100 mA | Valid (ALERT) |
| R6 | 0 V | Valid (NORMAL) | R12 | 101 mA | FAULT |

R13: threshold of 200 V → FAULT (threshold out of range). R14: value of 42.5 V → FAULT (not a whole number).

## What the tests found, and the fix

| | Task 02 simulator | Fixed simulator |
|---|---|---|
| Normal (N1) | PASS | PASS |
| Missing fields, empty files (M1 to M4) | PASS | PASS |
| **Missing readings, broken timeline (M5 to M7)** | **FAIL** | PASS |
| Out of range (R1 to R14) | PASS | PASS |
| **Total** | **19 of 22** | **22 of 22** |

**Finding:** the Task 02 simulator validated each timestamp's format but never compared it to the previous reading. A jump from 08:00 to 12:00 went through without any warning, so lost readings were invisible.

**Fix (in `simulator.py`):** an interval check runs before each reading:
- **Gap:** if the time since the previous reading is more than the expected 1 hour, log `WARNING gap before SAMPLE-x: N missed readings`. A 4-hour jump means 3 missed readings.
- **Irregular interval:** if the gap is not a whole number of hours (e.g. 90 minutes), log a warning.
- **Broken timeline:** if the timestamp is the same as or earlier than the previous one, log `ERROR broken timeline`.
- **Recovery, not repair:** after a warning or error, the firmware resyncs. The new reading becomes the baseline for the next check. Missing readings are **never filled in**.
- The summary line now also reports missed readings and timeline errors.

All 19 tests that passed before still pass after the fix, so the change did not break existing behaviour.

## Original-to-output workflow

1. **Start from Task 02.** `checker.py` was reused unchanged. The Task 02 simulator was copied unchanged to `baseline/simulator_task02.py`.
2. **Design the tests.** Missing samples (empty fields, empty files, gaps, broken timeline) and out-of-range values (boundary value analysis on every sensor range).
3. **Create synthetic inputs.** 12 small files in `inputs/synthetic/`, each built for specific tests. Boundary files use readings one hour apart so the gap check does not interfere.
4. **Write the test runner.** `run_tests.py` runs any simulator on every input and records results.
5. **Run before the fix.** 19 of 22 passed (`outputs/before-fix-*`).
6. **Fix the simulator.** Added the interval check to `simulator.py`.
7. **Run after the fix.** 22 of 22 passed (`outputs/after-fix-*`). Results recorded in `outputs/validation-template.csv`.

No original input file was modified, and no missing values or readings were filled in.

## Assumptions

- Readings are expected **exactly once an hour**, as in the practice data (08:00, 09:00, 10:00 …). The interval is one shared stream for all sensors, not one per sensor.
- Units and ranges are those defined in Task 01: voltage 0 to 100 V, current 0 to 100 mA, temperature -40 to 125 °C.
- On real hardware, a standard unipolar ADC cannot report below 0 (it clamps at 0 raw counts), so -1 V or -1 mA can only come from corrupted data or a software error. They are still tested and rejected.

## Limitations

- **Missed readings do not change any sensor's state.** The firmware cannot know which sensor a lost reading belonged to, so a gap is logged but every sensor keeps its last state, which may now be out of date.
- **The expected interval is fixed** at 1 hour in the code. A system with a different reading rate would need it changed.
- **Gaps are detected from timestamps only.** Sample IDs are not checked for skipped numbers, so a reading lost with a correct timestamp sequence would not be noticed this way.
- **A reading of exactly 100 V may be ADC saturation.** The divider maps 100 V to the full 3.3 V ADC input, so a true voltage above 100 V would also read as 100 V and pass as valid.
- **Tests check printed output.** The runner matches text in the simulator's output, so changing the wording of log messages would require updating the test patterns.
- **Still a simulation.** The tests run on a computer with file input, not on a microcontroller with real sensor timing. The no-hysteresis limitation from Task 02 still applies.
