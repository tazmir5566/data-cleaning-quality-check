"""Command line interface:  python -m lead_qa <command> ..."""

from __future__ import annotations

import argparse
import csv
import json
import platform
import sys
from datetime import date, datetime, timezone
from pathlib import Path

from . import __version__
from .audit import (append_audit, prepare_run_dir, preserve_raw, read_audit, sha256_file,
                    write_csv, write_json)
from .crm import load_config, map_rows
from .dashboard import render_dashboard
from .email_checks import check_email
from .enrich import ENRICH_COLUMNS, enrich
from .pipeline import HeaderError, build_summary, run_pipeline

ISSUE_HEADERS = ["issue_id", "record_ids", "issue_type", "field", "description", "action_taken"]


def _issue_rows(issues) -> list[dict]:
    return [{"issue_id": f"I{n:02d}", "record_ids": "; ".join(i.record_ids), "issue_type": i.issue_type,
             "field": i.field, "description": i.description, "action_taken": i.action}
            for n, i in enumerate(issues, start=1)]


def _read_rows(path: Path) -> tuple[list[str], list[dict]]:
    with open(path, encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        return list(reader.fieldnames or []), list(reader)


def _write_text(path: Path, data: str) -> None:
    with open(path, "x", encoding="utf-8", newline="\n") as fh:
        fh.write(data)


def cmd_run(args) -> int:
    src = Path(args.input)
    run_id = args.run_id or datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    run_dir = prepare_run_dir(Path(args.out))
    raw_copy = preserve_raw(src, run_dir)
    raw_bytes = raw_copy.read_bytes()
    try:
        res = run_pipeline(raw_bytes, synthetic=args.synthetic, run_id=run_id)
    except HeaderError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    issue_rows = _issue_rows(res.issues)
    manifest = {"tool": "lead_qa", "tool_version": __version__, "python": platform.python_version(),
                "run_id": run_id, "synthetic": args.synthetic, "input_file": src.name,
                "input_sha256": sha256_file(raw_copy), "records_in": res.summary["records_in"],
                "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    write_csv(run_dir / "cleaned.csv", res.headers, res.records)
    write_csv(run_dir / "issues.csv", ISSUE_HEADERS, issue_rows)
    append_audit(run_dir / "audit_log.jsonl", [dict(e, stage="clean") for e in res.audit])
    write_json(run_dir / "summary.json", res.summary)
    write_json(run_dir / "manifest.json", manifest)
    _write_text(run_dir / "dashboard.html", render_dashboard(res.summary, issue_rows, manifest))
    sc = res.summary["status_counts"]
    print(f"Run {run_id}: {res.summary['records_in']} in -> {res.summary['records_out']} out "
          f"(Ready {sc['Ready']}, Needs research {sc['Needs research']}, Needs review {sc['Needs review']}).")
    print(f"Wrote {run_dir}/ (cleaned.csv, issues.csv, audit_log.jsonl, summary.json, manifest.json, dashboard.html)")
    return 0


def cmd_enrich(args) -> int:
    run_dir = Path(args.run_dir)
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    headers, cleaned = _read_rows(run_dir / "cleaned.csv")
    src = Path(args.enrichment)
    n = len(list((run_dir / "raw").glob("enrichment-*"))) + 1
    preserve_raw(src, run_dir, f"enrichment-{n}-{src.name}")
    _, enr_rows = _read_rows(src)
    today = date.fromisoformat(args.today) if args.today else None
    rows, issues, audit = enrich(cleaned, enr_rows, manifest["run_id"], manifest["synthetic"], today)
    out_headers = headers + [c for c in ENRICH_COLUMNS if c not in headers]
    write_csv(run_dir / "enriched.csv", out_headers, rows)
    write_csv(run_dir / "enrichment_issues.csv", ["record_id", "issue_type", "detail", "action"], issues)
    append_audit(run_dir / "audit_log.jsonl", audit)
    summary = build_summary(rows, [], len(cleaned), 0, manifest["synthetic"], manifest["run_id"])
    by_type: dict[str, int] = {}
    for i in issues:
        by_type[i["issue_type"]] = by_type.get(i["issue_type"], 0) + 1
    summary["issue_records_by_type"] = by_type
    write_json(run_dir / "summary.enriched.json", summary)
    detail = [{"issue_id": f"E{k:02d}", "issue_type": i["issue_type"], "field": "", "description": i["detail"],
               "record_ids": i["record_id"], "action_taken": i["action"]} for k, i in enumerate(issues, 1)]
    _write_text(run_dir / "dashboard.enriched.html",
                render_dashboard(summary, detail, manifest, title="Lead list QA dashboard (after enrichment)"))
    print(f"Enrichment applied: {len(enr_rows)} row(s) read, {len(issues)} issue(s) logged. "
          f"Wrote enriched.csv, enrichment_issues.csv, dashboard.enriched.html in {run_dir}/")
    return 0


def cmd_map(args) -> int:
    run_dir = Path(args.run_dir)
    src = run_dir / ("enriched.csv" if (run_dir / "enriched.csv").exists() else "cleaned.csv")
    _, rows = _read_rows(src)
    cfg = load_config(Path(args.config) if args.config else None)
    headers, mapped, rejected = map_rows(rows, args.target, include=args.include,
                                         custom=not args.no_custom, config=cfg)
    out = run_dir / f"crm_{args.target}.csv"
    rej = run_dir / f"crm_{args.target}_rejected.csv"
    write_csv(out, headers, mapped)
    write_csv(rej, ["record_id", "reason"], rejected)
    print(f"{args.target}: {len(mapped)} record(s) exported, {len(rejected)} rejected (see {rej.name}). Source: {src.name}")
    return 0


def cmd_check_email(args) -> int:
    chk = check_email(args.address, args.website or "", synthetic=args.synthetic)
    print(json.dumps({"address": chk.address, "syntax": chk.syntax, "reason": chk.reason,
                      "domain": chk.domain, "flags": chk.flags,
                      "note": "Syntax/domain-format check only. No DNS or mailbox lookup was done."}, indent=2))
    return 0 if chk.syntax == "valid" else 1


def cmd_verify_log(args) -> int:
    entries = read_audit(Path(args.run_dir) / "audit_log.jsonl")
    manifest = json.loads((Path(args.run_dir) / "manifest.json").read_text(encoding="utf-8"))
    raw = Path(args.run_dir) / "raw" / manifest["input_file"]
    ok = sha256_file(raw) == manifest["input_sha256"]
    print(f"audit entries: {len(entries)}; raw input hash matches manifest: {ok}")
    return 0 if ok else 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="lead_qa", description="Offline CSV cleaning and QA for B2B contact lists.")
    p.add_argument("--version", action="version", version=f"lead_qa {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="Clean and QA a CSV into a new run directory")
    r.add_argument("input")
    r.add_argument("--out", required=True, help="New (or empty) run directory")
    r.add_argument("--synthetic", action="store_true", help="Input is fictional demo data: allow reserved test domains such as .example")
    r.add_argument("--run-id")
    r.set_defaults(func=cmd_run)

    e = sub.add_parser("enrich", help="Merge an enrichment CSV (with provenance) into a run")
    e.add_argument("run_dir")
    e.add_argument("enrichment")
    e.add_argument("--today", help="Override today's date (YYYY-MM-DD), mainly for tests")
    e.set_defaults(func=cmd_enrich)

    m = sub.add_parser("map", help="Export a CRM import file from a run")
    m.add_argument("run_dir")
    m.add_argument("--target", required=True, choices=sorted(load_config()))
    m.add_argument("--include", choices=["ready", "all"], default="ready")
    m.add_argument("--no-custom", action="store_true", help="Drop columns that need custom CRM fields")
    m.add_argument("--config", help="Path to a custom crm_mappings.json")
    m.set_defaults(func=cmd_map)

    c = sub.add_parser("check-email", help="Syntax/domain-format check for one address")
    c.add_argument("address")
    c.add_argument("--website")
    c.add_argument("--synthetic", action="store_true")
    c.set_defaults(func=cmd_check_email)

    v = sub.add_parser("verify-run", help="Confirm the preserved raw input still matches its recorded hash")
    v.add_argument("run_dir")
    v.set_defaults(func=cmd_verify_log)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (FileExistsError, FileNotFoundError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
