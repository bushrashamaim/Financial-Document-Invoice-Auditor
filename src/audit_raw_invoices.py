"""Audit raw invoice headers and line items without modifying source data."""
from __future__ import annotations

import argparse
import json
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

import numpy as np
import pandas as pd

SNAPSHOT_DATE = pd.Timestamp("2026-12-22")
QUANTILES = (0.01, 0.05, 0.50, 0.95, 0.99)


def load_csv(path: Path) -> pd.DataFrame:
    """Load UTF-8 CSV while treating empty strings and N/A as missing."""
    return pd.read_csv(path, encoding="utf-8-sig", keep_default_na=False,
                       na_values=["", "N/A", "n/a"])


def missing_percentages(df: pd.DataFrame) -> dict:
    return {column: round(float(df[column].isna().mean() * 100), 4)
            for column in df.columns}


def distribution(series: pd.Series) -> dict:
    counts = series.astype("string").fillna("<MISSING>").value_counts(dropna=False)
    return {str(key): int(value) for key, value in counts.items()}


def quantile_summary(series: pd.Series) -> dict:
    numeric = pd.to_numeric(series, errors="coerce").dropna()
    return {f"p{int(q * 100):02d}": round(float(numeric.quantile(q, interpolation="linear")), 2)
            for q in QUANTILES}


def decimal_value(value):
    if pd.isna(value):
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


def money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def arithmetic_checks(invoices: pd.DataFrame, items: pd.DataFrame) -> dict:
    """Check arithmetic independently of rows with missing required inputs."""
    inv = invoices.copy()
    for col in ("subtotal", "tax_rate", "tax_amount", "total_amount"):
        inv[col] = pd.to_numeric(inv[col], errors="coerce")
    item = items.copy()
    for col in ("quantity", "unit_price", "line_total"):
        item[col] = pd.to_numeric(item[col], errors="coerce")

    tax_missing = inv[["subtotal", "tax_rate", "tax_amount"]].isna().any(axis=1)
    total_missing = inv[["subtotal", "tax_amount", "total_amount"]].isna().any(axis=1)
    tax_mismatch = 0
    total_mismatch = 0
    for row in inv.loc[~tax_missing, ["subtotal", "tax_rate", "tax_amount"]].itertuples(index=False):
        expected = money(Decimal(str(row.subtotal)) * Decimal(str(row.tax_rate)))
        actual = Decimal(str(row.tax_amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        tax_mismatch += abs(expected - actual) > Decimal("0.01")
    for row in inv.loc[~total_missing, ["subtotal", "tax_amount", "total_amount"]].itertuples(index=False):
        expected = money(Decimal(str(row.subtotal)) + Decimal(str(row.tax_amount)))
        actual = Decimal(str(row.total_amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        total_mismatch += abs(expected - actual) > Decimal("0.01")

    line_missing = item[["quantity", "unit_price", "line_total"]].isna().any(axis=1)
    line_mismatch = 0
    for row in item.loc[~line_missing, ["quantity", "unit_price", "line_total"]].itertuples(index=False):
        expected = money(Decimal(str(row.quantity)) * Decimal(str(row.unit_price)))
        actual = Decimal(str(row.line_total)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        line_mismatch += abs(expected - actual) > Decimal("0.01")

    return {
        "missing_inputs": {
            "invoice_tax_calculation": int(tax_missing.sum()),
            "invoice_total_calculation": int(total_missing.sum()),
            "line_total_calculation": int(line_missing.sum()),
        },
        "mismatches_over_0_01": {
            "tax_amount": int(tax_mismatch),
            "invoice_total": int(total_mismatch),
            "line_total": int(line_mismatch),
        },
    }


def audit(invoices: pd.DataFrame, line_items: pd.DataFrame) -> dict:
    inv = invoices.copy()
    items = line_items.copy()

    # Normalize only for checks that explicitly require normalization.
    vendor = inv["vendor_id"].astype("string").str.strip()
    currency_norm = inv["currency"].astype("string").str.strip().str.upper()
    invoice_dates = pd.to_datetime(inv["invoice_date"], errors="coerce")
    tax_numeric = pd.to_numeric(inv["tax_rate"], errors="coerce")
    quantity = pd.to_numeric(items["quantity"], errors="coerce")
    unit_price = pd.to_numeric(items["unit_price"], errors="coerce")
    total_amount = pd.to_numeric(inv["total_amount"], errors="coerce")

    duplicate_invoice_ids = int(inv.loc[inv["invoice_id"].notna(), "invoice_id"].duplicated().sum())
    known_invoice_ids = set(inv["invoice_id"].dropna().astype(str))
    orphan_lines = int((~items["invoice_id"].astype("string").isin(known_invoice_ids)).sum())

    normalized_currency_counts = currency_norm.fillna("<MISSING>").value_counts().to_dict()
    total_by_currency = {}
    for currency, group in inv.assign(_currency=currency_norm).groupby("_currency", dropna=False):
        key = "<MISSING>" if pd.isna(currency) else str(currency)
        total_by_currency[key] = quantile_summary(group["total_amount"])

    issue_counts = {
        "duplicate_invoice_ids_beyond_first": duplicate_invoice_ids,
        "missing_vendor_ids": int(vendor.isna().sum() + vendor.eq("").fillna(False).sum()),
        "unique_vendors_after_trim_excluding_missing": int(vendor.dropna().replace("", pd.NA).dropna().nunique()),
        "future_invoice_dates_after_2026_12_22": int((invoice_dates > SNAPSHOT_DATE).sum()),
        "invalid_tax_rates_outside_0_to_1": int((tax_numeric.notna() & ((tax_numeric < 0) | (tax_numeric > 1))).sum()),
        "negative_quantities": int((quantity < 0).sum()),
        "nonpositive_or_nonwhole_quantities": int((quantity.notna() & ((quantity <= 0) | (quantity % 1 != 0))).sum()),
        "negative_unit_prices": int((unit_price < 0).sum()),
        "orphan_line_items_without_matching_invoice": orphan_lines,
        "invalid_invoice_dates": int(pd.to_datetime(inv["invoice_date"], errors="coerce").isna().sum()),
        "invalid_due_dates": int(pd.to_datetime(inv["due_date"], errors="coerce").isna().sum()),
    }

    return {
        "metadata": {
            "snapshot_date": "2026-12-22",
            "invoice_header_records": int(len(inv)),
            "line_item_records": int(len(items)),
            "note": "Raw source files are analyzed without cleaning or modifying records."
        },
        "missing_value_percentages": {
            "invoices": missing_percentages(inv),
            "line_items": missing_percentages(items),
        },
        "duplicate_invoice_ids_beyond_first": duplicate_invoice_ids,
        "unique_vendor_count_after_trimming": issue_counts["unique_vendors_after_trim_excluding_missing"],
        "currency_distribution_as_received": distribution(inv["currency"]),
        "currency_distribution_normalized_uppercase_trimmed": {
            str(k): int(v) for k, v in normalized_currency_counts.items()
        },
        "tax_rate_distribution_as_received": distribution(inv["tax_rate"]),
        "total_amount_quantiles_pooled": quantile_summary(total_amount),
        "total_amount_quantiles_by_normalized_currency": total_by_currency,
        "data_quality_issue_counts": issue_counts,
        "arithmetic_validation": arithmetic_checks(inv, items),
    }


def main():
    parser = argparse.ArgumentParser(description="Audit raw invoice and line-item CSV files.")
    parser.add_argument("--invoices", type=Path, default=Path("data/raw/invoices.csv"))
    parser.add_argument("--line-items", type=Path, default=Path("data/raw/line_items.csv"))
    parser.add_argument("--output", type=Path, default=Path("reports/day1_invoice_audit.json"))
    args = parser.parse_args()

    invoices = load_csv(args.invoices)
    line_items = load_csv(args.line_items)
    results = audit(invoices, line_items)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Audit complete: {args.output}")
    print(f"Invoice rows: {len(invoices):,} | Line-item rows: {len(line_items):,}")
    print("Issue counts:", json.dumps(results["data_quality_issue_counts"], indent=2))


if __name__ == "__main__":
    main()
