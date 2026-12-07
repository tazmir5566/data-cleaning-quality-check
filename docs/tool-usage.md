# Tool usage

`lead_qa` cleans a contact CSV and produces a QA report. Standard library only, Python 3.10+.

## Commands

| Command | Purpose |
| --- | --- |
| `python -m lead_qa run INPUT.csv --out RUN_DIR [--synthetic] [--run-id ID]` | Clean and QA a list into a new run folder |
| `python -m lead_qa enrich RUN_DIR ENRICHMENT.csv` | Merge researched or verified values, with provenance |
| `python -m lead_qa map RUN_DIR --target hubspot\|salesforce\|gohighlevel\|airtable` | Export a CRM import file plus a rejected-records file |
| `python -m lead_qa check-email ADDRESS [--website DOMAIN]` | Syntax and domain-format check for one address |
| `python -m lead_qa verify-run RUN_DIR` | Confirm the preserved raw input still matches its recorded SHA-256 |

`--synthetic` is for fictional demo data. It lets reserved test domains such as `.example` pass. Without it, a reserved domain counts as an invalid email, because real mail can never go there.

## Input columns

Only an email column is required. These names are recognised (case and spaces ignored): `company_name`/`company`, `website`/`url`, `first_name`/`first`, `last_name`/`last`, `job_title`/`title`, `email`/`email_address`/`business_email`, `city`, `state`, `country`, and `record_id`/`id`. Any other columns are kept as they are.

## Run folder

| File | Contents |
| --- | --- |
| `raw/` | Byte-for-byte copy of every input file. Never overwritten |
| `cleaned.csv` | Cleaned records, with `source_record_ids`, email check columns, `qa_status`, `qa_flags`, `qa_notes` |
| `issues.csv` | Issues grouped by type, with the records affected and the action taken |
| `audit_log.jsonl` | One line per change: time, record, field, before, after, rule. Append-only |
| `manifest.json`, `summary.json` | Tool version, input SHA-256, counts |
| `dashboard.html` | Local QA dashboard (counts only) |
| `enriched.csv`, `enrichment_issues.csv`, `dashboard.enriched.html` | Written by `enrich` |
| `crm_<target>.csv`, `crm_<target>_rejected.csv` | Written by `map` |

A run folder must be new or empty. The tool will not reuse one, so earlier raw inputs and audit logs cannot be overwritten.

## QA status

| Status | Meaning |
| --- | --- |
| Ready | All required fields present (company, website, first and last name, job title, email) and nothing flagged |
| Needs research | A required field is missing, or an external check marked the email Invalid |
| Needs review | Possible duplicate, a value starting with `=`, `+`, `-` or `@` (spreadsheet formula risk), a non-ASCII email that was not syntax-checked, or an enrichment conflict |

Research takes precedence over review.

## Email fields

| Field | Meaning |
| --- | --- |
| `email_syntax_check` | `Valid syntax`, `Invalid syntax (cleared)`, `Missing` or `Not checked (non-ASCII)` |
| `email_domain_flags` | `role_based`, `free_mail_style`, `reserved_domain`, `domain_differs_from_website` |
| `email_verification_status` | `Not checked` until an external result is recorded through `enrich`. Allowed: Verified, Catch-all / Uncertain, Invalid, Not found, Not checked |
| `email_verification_tool`, `email_verification_date` | Which tool, and when |

A valid-syntax result is not a verification result and does not mean the address can receive mail.

## Known limits

- Capitalisation fixes only touch names written entirely in lower or upper case. `mcdonald` becomes `Mcdonald`; `McDonald` is left alone.
- State codes are only normalised for US records. Other countries' regions are left as found.
- Quoted local parts (`"john smith"@example.org`) and IP-literal domains are treated as invalid.
- Free-mail detection is a short built-in list and is a flag, not a verdict.
- No disposable-address list, no DNS, no SMTP. Use a verification service for those and record its result with `enrich`.
