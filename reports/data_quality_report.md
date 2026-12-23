# Day 1 Data Quality Report

This audit analyzed 50,000 invoice headers and 150,000 line items from the synthetic snapshot dated 22 December 2026. Original CSV files were carefully preserved. Empty fields and `N/A` were treated as missing.

The header issue is vendor identification: 505 records (1.01%) have no vendor ID. This weakens supplier-level spend analysis, duplicate detection, and payment reconciliation. After trimming whitespace and excluding missing values, the dataset contains 1,200 distinct vendors. There are 250 duplicate invoice IDs beyond their first occurrence. Duplicate headers can inflate spend totals or cause incorrect joins. Review these records against source documents and establish a reliable unique key before processing.

The date check found 195 invoice dates later than the snapshot. These may be future-dated or incorrect, distorting period reporting. The tax audit found 295 values outside the permitted training range of 0 through 1. Verify these values against source evidence rather than converting them, because incorrect rates affect liabilities and invoice totals. Currency values also contain formatting variants; the JSON includes received values and trimmed uppercase codes.

Line-item validation found 460 negative quantities and 210 negative unit prices. Negative quantities violate the positive-whole-number convention, while negative prices can produce misleading line totals. Missingness is limited but present: vendor ID 1.01%, tax amount 0.29%, total amount 0.36%, quantity 0.10%, unit price 0.12%, and line total 0.0867%. Arithmetic checks separately report missing inputs and mismatches greater than 0.01; 295 tax amounts, 435 invoice totals, and 1,250 line totals fail the tolerance.

Recommended next steps are to quarantine flagged records without altering raw files, validate identifiers and dates against source documents, standardize currency codes, enforce quantity, price, and tax constraints at ingestion, and rerun the audit after corrections. Pooled amount quantiles are only a data check because currencies do not share a monetary unit.
