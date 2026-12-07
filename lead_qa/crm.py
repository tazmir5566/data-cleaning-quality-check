"""Map a cleaned/enriched list to a CRM import layout.

Only records that are safe to import are exported by default:
- qa_status must be "Ready" (use include="all" to override),
- an email whose external verification came back "Invalid" is never exported.
Everything else goes to a rejected file with a reason, so nothing disappears silently.
"""

from __future__ import annotations

import json
from pathlib import Path

CONFIG_PATH = Path(__file__).resolve().parent / "config" / "crm_mappings.json"


def load_config(path: Path | None = None) -> dict:
    with open(path or CONFIG_PATH, encoding="utf-8") as fh:
        return json.load(fh)["targets"]


def map_rows(rows: list[dict], target: str, *, include: str = "ready", custom: bool = True,
             config: dict | None = None) -> tuple[list[str], list[dict], list[dict]]:
    """Return (headers, mapped_rows, rejected_rows)."""
    cfg = (config or load_config())
    if target not in cfg:
        raise KeyError(f"Unknown CRM target '{target}'. Choose from: {', '.join(sorted(cfg))}")
    spec = cfg[target]
    cols = [c for c in spec["columns"] if custom or not c.get("custom")]
    headers = [c["header"] for c in cols]
    mapped, rejected = [], []
    for r in rows:
        reasons = []
        if include == "ready" and r.get("qa_status") != "Ready":
            reasons.append(f"qa_status is '{r.get('qa_status')}'")
        view = dict(r)
        if r.get("email_verification_status") == "Invalid":
            view["email"] = ""
            reasons.append("email failed external verification")
        for req in spec.get("required", []):
            if not view.get(req):
                reasons.append(f"missing required field '{req}' for {spec['object']}")
        any_of = spec.get("required_any", [])
        if any_of and not any(view.get(f) for f in any_of):
            reasons.append("needs at least one of: " + ", ".join(any_of))
        if reasons:
            rejected.append({"record_id": r.get("record_id", ""), "reason": "; ".join(reasons)})
            continue
        mapped.append({c["header"]: view.get(c["source"], "") for c in cols})
    return headers, mapped, rejected
