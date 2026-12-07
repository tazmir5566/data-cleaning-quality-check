# Data Cleaning and Quality Check

<!-- brand:cover -->
![Cover graphic for Data Cleaning and Quality Check: navy background, the B2B Lead Warriors name in teal and a small network of connected points](docs/cover.svg)
<!-- /brand:cover -->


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

<!-- brand:start -->
## Business problem

Raw contact exports carry duplicates, mixed formats and invalid emails that cause failed CRM imports and wasted outreach.

## Approach

Written cleaning rules, a Python tool that repeats them, the raw file kept untouched, an append-only audit log, CRM import files and a local QA dashboard.

## Sample output (demo)

![Demo output chart for Data Cleaning and Quality Check on synthetic data: cleaning run summary, with the figures listed in the table below](docs/sample-output.svg)

The same figures as text (demo, synthetic data; produced by this repository's code, from examples/sample-run/summary.json):

| Measure | Value |
| --- | --- |
| Records in | 20 |
| Records out | 18 |
| Exact duplicates merged | 2 |
| Issue groups logged | 16 |
| Records by review status: Ready | 10 |
| Records by review status: Needs research | 6 |
| Records by review status: Needs review | 2 |

Regenerate the image with `python -m tools.make_sample_output`; a test fails if the committed image no longer matches what the code produces.

## Features

- 20 messy rows cleaned to 18 with an issue log
- Email syntax and domain-format checks (no deliverability claims)
- Enrichment with required source and date fields
- CRM import files for HubSpot, Salesforce Lead, GoHighLevel and Airtable
- Counts-only local QA dashboard

## Test evidence

- Command: `python -m unittest discover -s tests -t . -v`
- 76 automated tests, all passing in a local run on December 8, 2026. The same command runs in GitHub Actions on every push.
- Included: tests that check the sample-output image is reproducible from the code, the cover is accessible, and the README keeps its business links.
- Limitation: Email checks cover syntax and domain format only: no DNS/MX lookups, mailbox checks or deliverability tests. CRM import files were not tested on a live CRM.

## Client benefits

- Every change is traceable to a rule and a log line
- The original file is never overwritten
- Import-ready files with rejects listed separately

These describe what the method provides on a sample, not results achieved for any client.

## Work with me

Need lead research, data cleaning or CRM-ready enrichment done carefully? [B2B Lead Warriors](https://www.b2bleadwarriors.com/) · [Contact](https://www.b2bleadwarriors.com/contact/) · [Upwork profile](https://www.upwork.com/freelancers/tazmirleadgenerationdatamining)

Upwork figures as of December 8, 2026, from an account screenshot provided by Tazmir Hossain: Top Rated Plus, 99% Job Success, $200K+ earned, 680+ total jobs (all contracts, not only completed ones), 17,500+ hours. This repository is a demonstration on synthetic data, not client work.
<!-- /brand:end -->
