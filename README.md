# Data Cleaning and Quality Check

A demonstration of how a messy contact list is turned into a consistent, usable file, with every change documented.

> **Synthetic data notice:** All companies, people, websites and emails here are fictional and use the reserved `.example` top-level domain. This is a demonstration project, not paid client work.

## Before and after

| | Count |
| --- | --- |
| Records in the raw file | 20 |
| Exact duplicates removed | 2 |
| Records in the cleaned file | 18 |
| — Ready to use | 10 |
| — Needs research (missing or invalid data) | 6 |
| — Needs review (possible duplicate, client decision) | 2 |
| Issues logged | 16 |

## Files

| Step | File | What it shows |
| --- | --- | --- |
| 1 | [`data/01-raw-sample-list.csv`](data/01-raw-sample-list.csv) | The original list with deliberate problems |
| 2 | [`data/02-cleaned-sample-list.csv`](data/02-cleaned-sample-list.csv) | The cleaned list, with `source_record_ids`, `qa_status` and `qa_notes` columns |
| 3 | [`data/03-issue-log.csv`](data/03-issue-log.csv) | Each issue found, the records affected and the action taken |
| — | [`docs/cleaning-rules.md`](docs/cleaning-rules.md) | The rules applied and how unclear cases were handled |

## Issues covered

- Duplicate records
- Inconsistent company names (`ACME ANALYTICS INC.` vs `Acme Analytics, Inc`)
- Extra whitespace and inconsistent capitalization
- Mixed website and location formats
- Missing required fields
- Invalid email formats

## Main principle

Cleaning fixes format, not facts. Missing or broken details are flagged for research rather than filled in by guesswork, and records that may or may not be duplicates are kept and marked for the client to decide. Every cleaned record can be traced back to its original row.

## Run it yourself

The cleaning in this repo is also available as a small command-line tool, `lead_qa`. It uses only the Python standard library (Python 3.10+).

```bash
python -m lead_qa run data/01-raw-sample-list.csv --out runs/demo --synthetic
python -m lead_qa enrich runs/demo examples/enrichment-example.csv
python -m lead_qa map runs/demo --target salesforce      # or hubspot, gohighlevel, airtable
python -m lead_qa verify-run runs/demo
python -m unittest discover -s tests -t .
```

Open `runs/demo/dashboard.html` in a browser for the local QA dashboard. It is one static file with no scripts and no network requests, and it shows counts only, never names or emails.

What it does:

- Applies the rules in [`docs/cleaning-rules.md`](docs/cleaning-rules.md). On the 20-row raw sample it produces the same 18 cleaned records, with the same Ready / Needs research / Needs review status, as the hand-cleaned file already in this repo. A test checks this on every change.
- Keeps the raw input untouched (copied into the run folder and hash-checked) and writes every change to an append-only audit log with before and after values.
- Checks email **syntax and domain format only**, plus flags for role-based, free-mail style and reserved test domains.
- Records external email-verification results only when the tool name and check date are supplied, kept in separate fields from the source and date.
- Exports CRM import files and lists every record it left out, with the reason.

What it does not do: it makes no DNS or mail-server lookups, so it says nothing about whether an address is deliverable. It never guesses a missing value.

| Doc | Contents |
| --- | --- |
| [`docs/tool-usage.md`](docs/tool-usage.md) | Commands, output files, status rules, limits |
| [`docs/enrichment-workflow.md`](docs/enrichment-workflow.md) | Enrichment file format, provenance rules, conflicts |
| [`docs/crm-mapping.md`](docs/crm-mapping.md) | CRM field mappings and what has and has not been checked |
| [`examples/sample-run/`](examples/sample-run/) | A complete run on the synthetic sample, including the raw input copy and audit log |

> **Data handling:** do not put real client data in this public repository. `runs/` is git-ignored for that reason. Run the tool on a private machine and keep client files out of version control.

---

Prepared by [Tazmir Hossain](https://github.com/tazmir5566) · B2B Lead Warriors
