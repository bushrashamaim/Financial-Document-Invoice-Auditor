# Financial Document & Invoice Auditor

A Python-based Day 1 data-ingestion and auditing pipeline for synthetic invoice headers and line-item records. It profiles missing values, duplicate invoice IDs, vendors, currencies, tax rates, amount quantiles, and common data-quality issues.

## Project structure

```text
.
├── src/
│   └── audit_raw_invoices.py
├── tests/
│   └── test_audit.py
├── configs/
├── data/
│   ├── raw/              # Put the original CSV files here
│   └── quarantine/
├── reports/
│   ├── day1_invoice_audit.json
│   └── data_quality_report.md
├── requirements.txt
├── .gitignore
└── README.md
```

## Requirements

- Python 3.10 or newer
- pip

## Installation

```bash
python -m venv .venv
```

Activate the environment:

**Windows PowerShell**
```powershell
.\.venv\Scripts\Activate.ps1
```

**macOS/Linux**
```bash
source .venv/bin/activate
```

Install pinned dependencies:

```bash
pip install -r requirements.txt
```

## Dataset setup

Download and extract `Invoice_Audit_Interns.zip`. Place `invoices.csv` and `line_items.csv` inside `data/raw/`. Keep both originals unchanged. `START_HERE.txt` contains the dataset field definitions and audit conventions.

## Run the audit

From the repository root:

```bash
python src/audit_raw_invoices.py
```

Optional custom paths:

```bash
python src/audit_raw_invoices.py --invoices data/raw/invoices.csv --line-items data/raw/line_items.csv --output reports/day1_invoice_audit.json
```

The script writes a machine-readable JSON report to `reports/day1_invoice_audit.json`. It does not clean, overwrite, or remove source records.

## Run tests

```bash
pytest -q
```

## Summary of findings

The supplied snapshot contains 50,000 invoice headers and 150,000 line items. The generated JSON report contains column-level missing percentages, duplicate invoice ID counts, distinct vendor count, raw and normalized currency distributions, raw tax-rate distribution, pooled and currency-specific total amount quantiles, data-quality issue counts, and arithmetic validation results. See `reports/data_quality_report.md` for the human-readable findings.

## Audit decisions

- Future invoice dates are checked against the documented snapshot date, 2026-12-22.
- Empty fields and `N/A` are treated as missing.
- Vendor IDs are trimmed before counting distinct vendors.
- Currency codes are profiled as received and also normalized by trimming and uppercasing.
- Quantiles use nonmissing raw `total_amount` values and linear interpolation. Pooled amounts are a data check only because currencies have different units.
- Quantity validation expects positive whole numbers; unit prices must be nonnegative; training tax rates must be between 0 and 1 inclusive.
- Monetary calculations use decimal half-up rounding to two places; missing inputs are reported separately from arithmetic mismatches.
