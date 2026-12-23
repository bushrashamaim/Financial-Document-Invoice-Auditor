import pandas as pd
from src.audit_raw_invoices import audit, quantile_summary


def test_quantiles_use_linear_interpolation():
    result = quantile_summary(pd.Series([0, 10, 20, 30, 40]))
    assert result["p50"] == 20.0


def test_audit_counts_duplicates_vendors_and_invalid_values():
    invoices = pd.DataFrame({
        "invoice_id": ["I1", "I1", "I2"],
        "vendor_id": [" V1 ", None, "V2"],
        "invoice_date": ["2026-12-23", "2026-12-01", "2026-12-01"],
        "due_date": ["2027-01-01"] * 3,
        "currency": ["usd", " USD ", "PKR"],
        "subtotal": [100, 10, 20],
        "tax_rate": [0.05, 1.2, 0.10],
        "tax_amount": [5, 12, 2],
        "total_amount": [105, 22, 22],
        "payment_status": ["Paid"] * 3,
    })
    items = pd.DataFrame({
        "line_item_id": ["L1", "L2"],
        "invoice_id": ["I1", "MISSING"],
        "product_name": ["Pen", "Paper"],
        "quantity": [-1, 2],
        "unit_price": [5, 3],
        "line_total": [-5, 6],
    })
    result = audit(invoices, items)
    issues = result["data_quality_issue_counts"]
    assert issues["duplicate_invoice_ids_beyond_first"] == 1
    assert issues["missing_vendor_ids"] == 1
    assert issues["unique_vendors_after_trim_excluding_missing"] == 2
    assert issues["future_invoice_dates_after_2026_12_22"] == 1
    assert issues["invalid_tax_rates_outside_0_to_1"] == 1
    assert issues["negative_quantities"] == 1
    assert issues["orphan_line_items_without_matching_invoice"] == 1
