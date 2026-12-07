"""Cleaning + QA pipeline.

Principle (same as the written cleaning rules): clean FORMAT, never FACTS.
Missing or broken values are flagged for research, not filled in or guessed.
Every change is recorded to the audit log with before/after values.
"""

from __future__ import annotations

import csv
import io
from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable

from . import text
from .email_checks import check_email, domain_problem

CANONICAL = ["company_name", "website", "first_name", "last_name", "job_title",
             "email", "city", "state", "country"]
REQUIRED = ["company_name", "website", "first_name", "last_name", "job_title", "email"]

ALIASES = {
    "record_id": "record_id", "id": "record_id",
    "company_name": "company_name", "company": "company_name", "organization": "company_name",
    "organisation": "company_name", "account_name": "company_name",
    "website": "website", "url": "website", "web_site": "website",
    "first_name": "first_name", "firstname": "first_name", "first": "first_name",
    "contact_first_name": "first_name",
    "last_name": "last_name", "lastname": "last_name", "last": "last_name",
    "contact_last_name": "last_name",
    "job_title": "job_title", "title": "job_title", "jobtitle": "job_title",
    "email": "email", "email_address": "email", "business_email": "email",
    "city": "city", "state": "state", "country": "country",
}

# Columns the pipeline adds. Verification/provenance columns exist from the
# start (empty / "Not checked") so the schema never changes after enrichment.
QA_COLUMNS = ["email_syntax_check", "email_domain_flags", "email_verification_status",
              "email_verification_tool", "email_verification_date",
              "qa_status", "qa_flags", "qa_notes"]

READY, RESEARCH, REVIEW = "Ready", "Needs research", "Needs review"

RULES = {
    "trim_whitespace": ("Extra whitespace", "Leading, trailing or repeated spaces", "Trimmed"),
    "standardize_case": ("Inconsistent capitalization", "Names, titles or cities in all caps or all lowercase", "Converted to standard case"),
    "standardize_company": ("Inconsistent company name", "Capitalization or punctuation variants", "Standardized"),
    "standardize_website": ("Inconsistent website format", "Protocol, www., path or uppercase", "Standardized to bare lowercase domain"),
    "split_city_state": ("Mixed location format", "City and state combined in one field", "Split into city and state fields"),
    "standardize_state": ("Mixed location format", "State written as full name or lowercase", "Converted to two-letter state code"),
    "standardize_country": ("Mixed location format", "Country written as USA, US, U.S. or lowercase", "Standardized country name"),
    "lowercase_email": ("Inconsistent capitalization", "Email address contained uppercase letters", "Lowercased"),
}


@dataclass
class Issue:
    issue_type: str
    description: str
    action: str
    field: str
    record_ids: list[str] = field(default_factory=list)


@dataclass
class Result:
    headers: list[str]
    records: list[OrderedDict]
    issues: list[Issue]
    audit: list[dict]
    summary: dict


class HeaderError(ValueError):
    pass


def read_csv_text(raw_bytes: bytes) -> tuple[list[str], list[dict]]:
    text_data = raw_bytes.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text_data, newline=""))
    if not reader.fieldnames:
        raise HeaderError("The CSV has no header row.")
    names = [h.strip() for h in reader.fieldnames]
    if len(set(n.lower() for n in names)) != len(names):
        raise HeaderError("The CSV has duplicate column names.")
    rows = []
    for row in reader:
        rows.append({(k or "").strip(): (v if v is not None else "") for k, v in row.items()})
    return names, rows


def map_headers(names: list[str]) -> tuple[dict[str, str], list[str]]:
    """Return ({input header: canonical name}, [extra columns kept as-is])."""
    mapping: dict[str, str] = {}
    used: set[str] = set()
    extras = []
    for n in names:
        key = n.lower().replace(" ", "_").replace("-", "_")
        canon = ALIASES.get(key)
        if canon and canon not in used:
            mapping[n] = canon
            used.add(canon)
        else:
            extras.append(n)
    missing = [c for c in ("email",) if c not in used]
    if missing:
        raise HeaderError("Required column not found: " + ", ".join(missing)
                          + ". Accepted names include: email, email_address, business_email.")
    return mapping, extras


def _starts_formula(value: str) -> bool:
    return bool(value) and value[0] in "=+-@\t\r"


def compute_status(rec: dict) -> tuple[str, list[str]]:
    """Single source of truth for qa_status. Precedence: research > review > ready."""
    reasons_research, reasons_review = [], []
    missing = [f for f in REQUIRED if not rec.get(f)]
    if missing:
        reasons_research.append("Missing: " + ", ".join(missing))
    if rec.get("email_verification_status") == "Invalid":
        reasons_research.append("Email failed external verification")
    flags = set(filter(None, rec.get("qa_flags", "").split("; ")))
    if "possible_duplicate" in flags:
        reasons_review.append("Possible duplicate")
    if "formula_like_value" in flags:
        reasons_review.append("Value starts with = + - @ (spreadsheet formula risk)")
    if "non_ascii_unchecked" in flags:
        reasons_review.append("Non-ASCII email not syntax-checked")
    if "enrichment_conflict" in flags:
        reasons_review.append("Enrichment value conflicts with existing value")
    if reasons_research:
        return RESEARCH, reasons_research + reasons_review
    if reasons_review:
        return REVIEW, reasons_review
    return READY, []


def run_pipeline(raw_bytes: bytes, *, synthetic: bool = False, run_id: str = "run",
                 now: Callable[[], datetime] | None = None) -> Result:
    now = now or (lambda: datetime.now(timezone.utc))
    names, rows = read_csv_text(raw_bytes)
    mapping, extras = map_headers(names)
    inv = {v: k for k, v in mapping.items()}

    audit: list[dict] = []
    issue_map: "OrderedDict[tuple, Issue]" = OrderedDict()

    def add_issue(itype: str, desc: str, action: str, fld: str, rid: str) -> None:
        key = (itype, desc, action)
        issue = issue_map.setdefault(key, Issue(itype, desc, action, ""))
        if rid not in issue.record_ids:
            issue.record_ids.append(rid)
        fields = [f for f in issue.field.split(", ") if f]
        if fld not in fields:
            fields.append(fld)
        issue.field = ", ".join(fields)

    def log(src_id: str, fld: str, before: str, after: str, rule: str) -> None:
        audit.append({"ts": now().isoformat(timespec="seconds"), "run_id": run_id,
                      "source_record_id": src_id, "field": fld,
                      "before": before, "after": after, "rule": rule})

    # 1. Normalise each input row -------------------------------------------------
    work: list[dict] = []
    for i, row in enumerate(rows, start=1):
        src_id = (row.get(inv.get("record_id", ""), "") or "").strip() or f"R{i:03d}"
        rec = {"source_id": src_id, "flags": [], "notes": []}
        raw = {c: row.get(inv.get(c, ""), "") or "" for c in CANONICAL}
        for extra in extras:
            rec["x_" + extra] = row.get(extra, "") or ""

        def apply(fld: str, rule: str, new: str, cur: str, itype=None, desc=None, action=None) -> str:
            if new != cur:
                log(src_id, fld, cur, new, rule)
                t, d, a = RULES.get(rule, (itype, desc, action))
                add_issue(itype or t, desc or d, action or a, fld, src_id)
            return new

        vals = {}
        for c in CANONICAL:
            original = raw[c]
            collapsed = text.collapse(original)
            if collapsed != original and original.strip() != "":
                apply(c, "trim_whitespace", collapsed, original)
            vals[c] = collapsed

        vals["company_name"] = apply("company_name", "standardize_company",
                                     text.clean_company(vals["company_name"]), vals["company_name"])
        vals["first_name"] = apply("first_name", "standardize_case", text.title_name(vals["first_name"]), vals["first_name"])
        vals["last_name"] = apply("last_name", "standardize_case", text.title_name(vals["last_name"]), vals["last_name"])
        vals["job_title"] = apply("job_title", "standardize_case", text.title_job(vals["job_title"]), vals["job_title"])
        vals["website"] = apply("website", "standardize_website", text.clean_website(vals["website"]), vals["website"])

        city, state, did_split = text.split_city_state(vals["city"], vals["state"])
        if did_split:
            log(src_id, "city", vals["city"], city, "split_city_state")
            log(src_id, "state", vals["state"], state, "split_city_state")
            add_issue(*RULES["split_city_state"], "city/state", src_id)
        vals["city"], vals["state"] = city, state
        vals["city"] = apply("city", "standardize_case", text.title_city(vals["city"]), vals["city"])
        if vals["country"] == "" or text.normalise_country(vals["country"]) == "United States":
            vals["state"] = apply("state", "standardize_state", text.normalise_state(vals["state"]), vals["state"])
        vals["country"] = apply("country", "standardize_country", text.normalise_country(vals["country"]), vals["country"])

        # website must be a well-formed domain, otherwise flag (never fixed by guessing)
        if vals["website"] and domain_problem(vals["website"]):
            add_issue("Invalid website", "Website is not a well-formed domain", "Kept as found; marked Needs research", "website", src_id)
            rec["flags"].append("website_invalid")
            rec["notes"].append("Website is not a well-formed domain")

        # email
        email_in = vals["email"]
        chk = check_email(email_in, vals["website"], synthetic=synthetic)
        if chk.syntax == "valid":
            low = email_in.lower()
            vals["email"] = apply("email", "lowercase_email", low, email_in)
        elif chk.syntax == "invalid":
            log(src_id, "email", email_in, "", "clear_invalid_email:" + chk.reason)
            add_issue("Invalid email format", f"Email failed syntax check ({chk.reason})",
                      "Email cleared (original kept in audit log); record marked Needs research",
                      "email", src_id)
            rec["notes"].append(f"Invalid email in source ({chk.reason}). Cleared, not guessed.")
            vals["email"] = ""
        rec["email_check"] = chk
        rec["flags"].extend(chk.flags)
        if chk.syntax == "non_ascii":
            rec["notes"].append("Non-ASCII email kept but not syntax-checked.")

        # spreadsheet formula injection guard (flag only; value is not altered)
        for c in CANONICAL:
            if _starts_formula(vals[c]) and c != "email":
                rec["flags"].append("formula_like_value")
                add_issue("Formula-like value", "Value starts with = + - or @ and could run as a formula in a spreadsheet",
                          "Kept as found; marked Needs review", c, src_id)
                break

        rec["vals"] = vals
        work.append(rec)

    # 2. Duplicates ---------------------------------------------------------------
    merged: list[dict] = []
    by_exact: dict[tuple, dict] = {}
    exact_removed = 0
    for rec in work:
        v = rec["vals"]
        rec["source_ids"] = [rec["source_id"]]
        key = None
        if v["email"]:
            key = (v["email"], v["first_name"].lower(), v["last_name"].lower())
        if key and key in by_exact:
            keeper = by_exact[key]
            keeper["source_ids"].append(rec["source_id"])
            keeper["notes"].append(f"Exact duplicate merged ({rec['source_id']} removed).")
            exact_removed += 1
            add_issue("Duplicate record", "Exact duplicate (same person and email) after formatting",
                      "Removed; merged into the first record", "record", rec["source_id"])
            diffs = [c for c in CANONICAL if v[c] and keeper["vals"][c] and v[c] != keeper["vals"][c]]
            if diffs:
                keeper["notes"].append("Duplicate had different values for: " + ", ".join(diffs) + " (first record kept).")
                add_issue("Conflicting duplicate values", "Exact duplicate has different non-empty values",
                          "First record kept; difference noted", ", ".join(diffs), rec["source_id"])
            log(rec["source_id"], "record", "present", "merged", "exact_duplicate")
            continue
        if key:
            by_exact[key] = rec
        merged.append(rec)

    groups: dict[tuple, list[dict]] = {}
    for rec in merged:
        v = rec["vals"]
        if v["first_name"] and v["last_name"] and v["company_name"]:
            groups.setdefault((v["first_name"].lower(), v["last_name"].lower(),
                               text.company_key(v["company_name"])), []).append(rec)
    for grp in groups.values():
        if len(grp) > 1:
            ids = [r["source_ids"][0] for r in grp]
            for r in grp:
                r["flags"].append("possible_duplicate")
                others = ", ".join(i for i in ids if i != r["source_ids"][0])
                r["notes"].append(f"Possible duplicate of {others} (same name and company, different email or title). Kept both; client to confirm.")
            for rid in ids:
                add_issue("Possible duplicate (ambiguous)", "Same name and company, different email or title wording",
                          "Both kept; marked Needs review for client decision", "record", rid)

    # 3. Build output records, statuses, summary -------------------------------------
    width = max(2, len(str(len(merged))))
    out_headers = ["record_id", "source_record_ids"] + CANONICAL + extras + QA_COLUMNS
    records: list[OrderedDict] = []
    id_map: dict[str, str] = {}
    for n, rec in enumerate(merged, start=1):
        cid = f"C{n:0{width}d}"
        for s in rec["source_ids"]:
            id_map[s] = cid
        o = OrderedDict()
        o["record_id"] = cid
        o["source_record_ids"] = "; ".join(rec["source_ids"])
        for c in CANONICAL:
            o[c] = rec["vals"][c]
        for e in extras:
            o[e] = rec.get("x_" + e, "")
        chk = rec["email_check"]
        o["email_syntax_check"] = {"valid": "Valid syntax", "invalid": "Invalid syntax (cleared)",
                                   "missing": "Missing", "non_ascii": "Not checked (non-ASCII)"}[chk.syntax]
        o["email_domain_flags"] = "; ".join(chk.flags)
        o["email_verification_status"] = "Not checked" if o["email"] else "Not found"
        o["email_verification_tool"] = ""
        o["email_verification_date"] = ""
        o["qa_flags"] = "; ".join(dict.fromkeys(rec["flags"]))
        status, reasons = compute_status(o)
        o["qa_status"] = status
        notes = list(dict.fromkeys(rec["notes"]))
        miss = [f for f in REQUIRED if not o[f]]
        if chk.syntax == "invalid":  # already reported as an invalid email
            miss = [m for m in miss if m != "email"]
        if miss:
            add_issue("Missing required field", "Missing: " + ", ".join(miss),
                      "Kept; marked Needs research", ", ".join(miss), rec["source_ids"][0])
            notes.append("Missing: " + ", ".join(miss) + ".")
        if "role_based" in rec["flags"]:
            notes.append("Role-based email address; does not identify one decision-maker.")
        if "free_mail_style" in rec["flags"]:
            notes.append("Free-mail style domain; company is not inferred from it.")
        if "domain_differs_from_website" in rec["flags"]:
            notes.append("Email domain differs from the company website.")
        o["qa_notes"] = " ".join(notes)
        records.append(o)

    for ent in audit:
        ent["cleaned_record_id"] = id_map.get(ent["source_record_id"], "")

    issues = list(issue_map.values())
    summary = build_summary(records, issues, len(rows), exact_removed, synthetic, run_id)
    return Result(out_headers, records, issues, audit, summary)


def build_summary(records, issues, rows_in, exact_removed, synthetic, run_id) -> dict:
    status_counts = {READY: 0, RESEARCH: 0, REVIEW: 0}
    syntax_counts: dict[str, int] = {}
    flag_counts: dict[str, int] = {}
    verif_counts: dict[str, int] = {}
    for r in records:
        status_counts[r["qa_status"]] = status_counts.get(r["qa_status"], 0) + 1
        syntax_counts[r["email_syntax_check"]] = syntax_counts.get(r["email_syntax_check"], 0) + 1
        verif_counts[r["email_verification_status"]] = verif_counts.get(r["email_verification_status"], 0) + 1
        for f in set(filter(None, (r["email_domain_flags"] + "; " + r["qa_flags"]).split("; "))):
            flag_counts[f] = flag_counts.get(f, 0) + 1  # once per record
    issue_types: dict[str, int] = {}
    for i in issues:
        issue_types[i.issue_type] = issue_types.get(i.issue_type, 0) + len(set(i.record_ids))
    return {
        "run_id": run_id,
        "synthetic": synthetic,
        "records_in": rows_in,
        "records_out": len(records),
        "exact_duplicates_merged": exact_removed,
        "status_counts": status_counts,
        "email_syntax_counts": syntax_counts,
        "email_verification_counts": verif_counts,
        "flag_counts": flag_counts,
        "issue_groups": len(issues),
        "issue_records_by_type": issue_types,
        "limits": [
            "Checks cover formatting and email syntax/domain format only.",
            "No DNS/MX lookups, mailbox checks or deliverability tests were performed.",
            "'Not checked' means no external verification result has been recorded.",
        ],
    }
