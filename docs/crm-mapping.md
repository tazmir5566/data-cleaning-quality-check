# CRM mapping

`python -m lead_qa map RUN_DIR --target <crm>` writes `crm_<target>.csv` and `crm_<target>_rejected.csv`. The layouts live in [`lead_qa/config/crm_mappings.json`](../lead_qa/config/crm_mappings.json) and can be copied and edited (`--config`).

| Target | Object | Required to export | What has been checked |
| --- | --- | --- | --- |
| `salesforce` | Lead | Last name, company | API field names match Salesforce's Lead object reference, which lists Company and LastName as required. Not tested against a live org |
| `hubspot` | Contact | Email | Standard property labels from HubSpot's default contact properties. HubSpot treats email as the primary identifier for contacts. Not tested against a live portal |
| `gohighlevel` | Contact | Email or phone | Suggested headers only. The "email or phone" rule is an assumption. Not checked against the current importer |
| `airtable` | Table you define | None | Generic layout. Airtable has no fixed schema, so rename the columns to match your table |

Importers let you map columns by hand, so treat the header text as a convenience, not a guarantee.

## Safe-by-default export

- Only `Ready` records are exported. Use `--include all` to export everything that meets the target's required fields.
- An email whose external verification came back `Invalid` is never exported.
- Every record that is left out is listed with the reason in the rejected file.

## Custom fields

Provenance columns (`email_verification_status`, `email_verification_date`, `email_source_url` and so on) have no standard CRM field. They are marked `custom` in the config. Create matching custom fields in the CRM first (for Salesforce, names ending in `__c`), or run with `--no-custom` to drop them.
