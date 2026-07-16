# DCC Bank Reconciliation Tool — MVP

An offline desktop tool to reconcile counter-entry transactions between two
bank statements (Excel/CSV). Fully local — no internet connection, no
external database server, no data leaves the machine.

## How it works

1. **Load** Account A and Account B statement files (CSV, XLS, or XLSX)
2. **Map columns** for each file (Date, Description, Reference, and either
   a single signed Amount column or separate Debit/Credit columns) — every
   bank exports its statements slightly differently, so this step happens
   per file, per load
3. **Select** one or more rows in Account A and one or more rows in Account
   B that you believe are counter-entries of each other. The app shows the
   live combined sum of your selection
4. When the combined sum equals **zero**, the "Match Selected" button
   activates — click it and those rows disappear from the working view
5. Repeat until done, then **Export Report** to generate a multi-sheet
   Excel file:
   - Matched Transactions (grouped by match ID)
   - Unmatched — Account A (whatever's left)
   - Unmatched — Account B (whatever's left)
   - Summary (counts and totals)

Everything is held in memory (pandas DataFrames) for the session only.
Nothing is written to disk until you explicitly export the report.

## Setup

Requires Python 3.9+.

```bash
pip install -r requirements.txt or py -3.12 -m pip install -r requirements.txt

python main.py or py -3.12 main.py

```

## Project structure

```
main.py                # entry point
main_window.py          # main UI window, orchestration logic
mapping_dialog.py        # per-file column mapping dialog
transaction_model.py      # Qt table model wrapping a pandas DataFrame
file_loader.py           # raw CSV/Excel reading
report_generator.py       # final Excel report writer
requirements.txt
```

## Notes / current MVP limitations (planned for v2)

- Matching is fully manual — no auto-suggest yet for exact-amount pairs
- No persistence between runs — if you close the app mid-reconciliation,
  you'll need to start over (v2 will add optional local save/resume via a
  local SQLite file)
- Date parsing assumes day-first format (DD-MM-YYYY) common in Indian bank
  exports; adjust in `mapping_dialog.py` (`dayfirst=True`) if your bank
  exports month-first dates
- No packaged .exe yet — this runs as a Python script for now. Once the
  matching workflow is confirmed to work well for your actual statement
  formats, we can package it with PyInstaller into a single .exe for
  distribution to non-technical staff

## Packaging as a standalone .exe (when ready)

```bash
pip install pyinstaller
pyinstaller --onefile --windowed --name DCCReconTool main.py
```

The executable will appear in `dist/DCCReconTool.exe` — fully self-contained,
no Python installation needed on the target machine.
