"""Enrichment workflow: merge researched/verified values into a cleaned list
WITHOUT losing provenance.

Rules
- Every enriched value needs a source type and a source date (YYYY-MM-DD, not in the future).
- Existing non-empty values are never overwritten. A different value is flagged
  as a conflict (record -> Needs review) and the existing value is kept.
- An email verification status is only recorded with the tool name and the check
  date. Otherwise it is downgraded to "Not checked".
- Phone numbers are labelled "Sourced" unless a separate check tool and date
  are supplied, in which case they are labelled "Checked". No active-line claim is made.
- Enriched emails go through the same syntax/domain checks as everything else.
"""

from __future__ import annotations

import re
from collections import OrderedDict
from datetime import date, datetime, timezone

from .email_checks import check_email
from .pipeline import compute_status

VERIFICATION_STATUSES = ["Verified", "Catch-all / Uncertain", "Invalid", "Not found", "Not checked"]
ENRICH_COLUMNS = [
    "email_source_type", "email_source_url", "email_source_date",
    "phone", "phone_status", "phone_source_type", "phone_source_url", "phone_source_date",
    "phone_check_tool", "phone_check_date",
]
PHONE_INPUT_COLUMNS = ["phone_check_tool", "phone_check_date"]
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _valid_date(value: str, today: date) -> bool:
    if not DATE_RE.match(value or ""):
        return False
    try:
        d = date.fromisoformat(value)
    except ValueError:
        return False
    return d <= today


def _valid_url(value: str) -> bool:
    return value == "" or bool(re.match(r"^https?://[^\s]+$", value))


def _phone_ok(value: str) -> bool:
    digits = re.sub(r"\D", "", value)
    return bool(re.fullmatch(r"[0-9()+\-.\s]+", value)) and 7 <= len(digits) <= 15


def enrich(cleaned: list[dict], enrichment: list[dict], run_id: str, synthetic: bool,
           today: date | None = None) -> tuple[list[OrderedDict], list[dict], list[dict]]:
    """Return (enriched_rows, issue_rows, audit_entries). Inputs are not mutated."""
    today = today or datetime.now(timezone.utc).date()
    rows = [OrderedDict(r) for r in cleaned]
    for r in rows:
        for c in ENRICH_COLUMNS:
            r.setdefault(c, "")
    by_id = {r["record_id"]: r for r in rows}
    issues: list[dict] = []
    audit: list[dict] = []
    stamp = lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")  # noqa: E731

    def issue(rid: str, kind: str, detail: str, action: str) -> None:
        issues.append({"record_id": rid, "issue_type": kind, "detail": detail, "action": action})

    def set_value(r, fld, new, rule):
        old = r.get(fld, "")
        if old != new:
            r[fld] = new
            audit.append({"ts": stamp(), "run_id": run_id, "stage": "enrich", "cleaned_record_id": r["record_id"],
                          "source_record_id": r["source_record_ids"], "field": fld, "before": old,
                          "after": new, "rule": rule})

    for e in enrichment:
        rid = (e.get("record_id") or "").strip()
        r = by_id.get(rid)
        if r is None:
            issue(rid, "Unknown record_id", "No cleaned record with this ID", "Row skipped")
            continue

        # ---- email ----------------------------------------------------------
        new_email = (e.get("email") or "").strip().lower()
        if new_email:
            stype = (e.get("email_source_type") or "").strip()
            sdate = (e.get("email_source_date") or "").strip()
            surl = (e.get("email_source_url") or "").strip()
            chk = check_email(new_email, r.get("website", ""), synthetic=synthetic)
            if not stype or not _valid_date(sdate, today):
                issue(rid, "Missing provenance", "email needs email_source_type and a valid, non-future email_source_date (YYYY-MM-DD)", "Email not applied")
            elif not _valid_url(surl):
                issue(rid, "Invalid source URL", "email_source_url must start with http:// or https://", "Email not applied")
            elif chk.syntax != "valid":
                issue(rid, "Invalid email format", f"Enriched email failed syntax check ({chk.reason})", "Email not applied")
            elif r["email"] and r["email"] != new_email:
                flags = [f for f in r["qa_flags"].split("; ") if f] + ["enrichment_conflict"]
                set_value(r, "qa_flags", "; ".join(dict.fromkeys(flags)), "enrichment_conflict")
                issue(rid, "Conflicting email", "Enriched email differs from the existing email", "Existing email kept; record marked Needs review")
            else:
                if not r["email"]:
                    set_value(r, "email", new_email, "enrich_email")
                    set_value(r, "email_syntax_check", "Valid syntax", "enrich_email")
                    set_value(r, "email_domain_flags", "; ".join(chk.flags), "enrich_email")
                    set_value(r, "email_verification_status", "Not checked", "enrich_email")
                set_value(r, "email_source_type", stype, "enrich_email")
                set_value(r, "email_source_url", surl, "enrich_email")
                set_value(r, "email_source_date", sdate, "enrich_email")

        # ---- verification -----------------------------------------------------
        vstat = (e.get("email_verification_status") or "").strip()
        if vstat:
            tool = (e.get("email_verification_tool") or "").strip()
            vdate = (e.get("email_verification_date") or "").strip()
            if vstat not in VERIFICATION_STATUSES:
                issue(rid, "Unknown verification status", f"'{vstat}' is not one of {VERIFICATION_STATUSES}", "Status not applied")
            elif vstat == "Not checked":
                pass
            elif vstat != "Not found" and not r["email"]:
                issue(rid, "Verification without email", "Record has no email to verify", "Status not applied")
            elif not tool or not _valid_date(vdate, today):
                issue(rid, "Missing provenance", "verification needs email_verification_tool and a valid, non-future email_verification_date", "Downgraded to Not checked")
            else:
                set_value(r, "email_verification_status", vstat, "enrich_verification")
                set_value(r, "email_verification_tool", tool, "enrich_verification")
                set_value(r, "email_verification_date", vdate, "enrich_verification")

        # ---- phone --------------------------------------------------------------
        phone = (e.get("phone") or "").strip()
        if phone:
            stype = (e.get("phone_source_type") or "").strip()
            sdate = (e.get("phone_source_date") or "").strip()
            surl = (e.get("phone_source_url") or "").strip()
            if not stype or not _valid_date(sdate, today):
                issue(rid, "Missing provenance", "phone needs phone_source_type and a valid, non-future phone_source_date", "Phone not applied")
            elif not _valid_url(surl):
                issue(rid, "Invalid source URL", "phone_source_url must start with http:// or https://", "Phone not applied")
            elif not _phone_ok(phone):
                issue(rid, "Invalid phone format", "Expected 7-15 digits with optional + ( ) - . and spaces", "Phone not applied")
            elif r["phone"] and r["phone"] != phone:
                issue(rid, "Conflicting phone", "Enriched phone differs from the existing phone", "Existing phone kept")
            else:
                ctool = (e.get("phone_check_tool") or "").strip()
                cdate = (e.get("phone_check_date") or "").strip()
                checked = bool(ctool) and _valid_date(cdate, today)
                if (ctool or cdate) and not checked:
                    issue(rid, "Missing provenance", "phone check needs phone_check_tool and a valid phone_check_date", "Labelled Sourced")
                set_value(r, "phone", phone, "enrich_phone")
                set_value(r, "phone_status", "Checked" if checked else "Sourced", "enrich_phone")
                for fld, val in (("phone_source_type", stype), ("phone_source_url", surl), ("phone_source_date", sdate)):
                    set_value(r, fld, val, "enrich_phone")
                if checked:
                    set_value(r, "phone_check_tool", ctool, "enrich_phone")
                    set_value(r, "phone_check_date", cdate, "enrich_phone")

    # statuses are always recomputed with the one shared rule
    for r in rows:
        status, _ = compute_status(r)
        set_value(r, "qa_status", status, "recompute_status")
    return rows, issues, audit
