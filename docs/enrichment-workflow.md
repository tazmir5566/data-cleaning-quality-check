# Enrichment workflow

Cleaning fixes format. Enrichment adds facts, so every added fact must say where it came from and when.

```
raw CSV  ->  run  ->  cleaned.csv  ->  (research / verify outside this tool)  ->  enrich  ->  enriched.csv  ->  map  ->  CRM file
```

## Enrichment file

One row per cleaned record, keyed by the cleaned `record_id` (for example `C05`). See [`examples/enrichment-example.csv`](../examples/enrichment-example.csv), which is entirely synthetic.

| Columns | Rule |
| --- | --- |
| `email`, `email_source_type`, `email_source_url`, `email_source_date` | Source type and a date (`YYYY-MM-DD`, not in the future) are required. The URL is optional but must start with `http://` or `https://`. It is stored as text and never fetched |
| `email_verification_status`, `email_verification_tool`, `email_verification_date` | Status must be one of Verified, Catch-all / Uncertain, Invalid, Not found, Not checked. Tool and date are required, otherwise the status is not recorded |
| `phone`, `phone_source_type`, `phone_source_url`, `phone_source_date` | Same provenance rule. 7 to 15 digits with optional `+ ( ) - .` and spaces |
| `phone_check_tool`, `phone_check_date` | If both are given the phone is `Checked`. Otherwise it is `Sourced`. Neither claims the line is active |

## Rules

1. **Nothing is overwritten.** If an enriched email differs from the existing one, the existing value is kept, the record is flagged `enrichment_conflict`, and its status becomes Needs review.
2. **No provenance, no change.** A value without a source type and date is rejected and listed in `enrichment_issues.csv`.
3. **Same checks as cleaning.** Enriched emails must pass the syntax and domain checks.
4. **Status is recomputed** with the same rule used at cleaning time.
5. **Everything is logged.** Each applied change is appended to `audit_log.jsonl`, and the enrichment file itself is copied to `raw/`.

Verification results come from whichever external tool you used. This tool records them. It does not produce them.
