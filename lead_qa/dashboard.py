"""Static, self-contained QA dashboard (one HTML file, no JavaScript, no network).

It shows counts and issue types only. Names, emails and phone numbers are never
written into the dashboard, so it is safe to screenshot or share. Everything
that comes from data is HTML-escaped.
"""

from __future__ import annotations

from html import escape

STATUS_COLOURS = {"Ready": "#1b7f5c", "Needs research": "#b45309", "Needs review": "#4338ca"}

CSS = """
body{font:15px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;margin:0;background:#f6f8fa;color:#14212b}
main{max-width:980px;margin:0 auto;padding:24px 20px 48px}
h1{font-size:22px;margin:0 0 4px} h2{font-size:16px;margin:28px 0 10px}
.sub{color:#516173;margin:0 0 18px;font-size:13px}
.banner{background:#fff7e0;border:1px solid #e9d28a;padding:10px 14px;border-radius:8px;margin:12px 0}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}
.card{background:#fff;border:1px solid #d9e0e7;border-radius:10px;padding:12px 14px}
.card b{display:block;font-size:26px;line-height:1.1}.card span{font-size:12px;color:#516173}
.bar{display:flex;height:22px;border-radius:6px;overflow:hidden;background:#e5eaef}
.bar div{height:100%}
.legend{display:flex;gap:16px;flex-wrap:wrap;margin-top:8px;font-size:13px}
.dot{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:6px}
table{border-collapse:collapse;width:100%;background:#fff;border:1px solid #d9e0e7;border-radius:8px;overflow:hidden;font-size:13px}
th,td{text-align:left;padding:7px 10px;border-bottom:1px solid #e8edf2;vertical-align:top}
th{background:#eef2f6;font-weight:600}
code{background:#eef2f6;padding:1px 5px;border-radius:4px;font-size:12px;word-break:break-all}
ul.limits{margin:6px 0 0 18px;padding:0;color:#34475a;font-size:13px}
"""


def _table(headers: list[str], rows: list[list[str]]) -> str:
    head = "".join(f"<th>{escape(h)}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{escape(str(c))}</td>" for c in r) + "</tr>" for r in rows)
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def render_dashboard(summary: dict, issues: list[dict], manifest: dict | None = None,
                     title: str = "Lead list QA dashboard") -> str:
    sc = summary["status_counts"]
    total = max(1, summary["records_out"])
    cards = [("Records in", summary["records_in"]), ("Records out", summary["records_out"]),
             ("Exact duplicates merged", summary["exact_duplicates_merged"]),
             ("Ready", sc.get("Ready", 0)), ("Needs research", sc.get("Needs research", 0)),
             ("Needs review", sc.get("Needs review", 0))]
    cards_html = "".join(f'<div class="card"><b>{escape(str(v))}</b><span>{escape(k)}</span></div>' for k, v in cards)
    segs = "".join(
        f'<div style="width:{100 * sc.get(k, 0) / total:.2f}%;background:{col}" title="{escape(k)}: {sc.get(k, 0)}"></div>'
        for k, col in STATUS_COLOURS.items())
    legend = "".join(
        f'<span><i class="dot" style="background:{col}"></i>{escape(k)} {sc.get(k, 0)}</span>'
        for k, col in STATUS_COLOURS.items())

    issue_rows = [[k, v] for k, v in sorted(summary["issue_records_by_type"].items(), key=lambda kv: -kv[1])]
    syntax_rows = [[k, v] for k, v in sorted(summary["email_syntax_counts"].items())]
    verif_rows = [[k, v] for k, v in sorted(summary["email_verification_counts"].items())]
    flag_rows = [[k, v] for k, v in sorted(summary["flag_counts"].items())]
    detail_rows = [[i.get("issue_id", ""), i["issue_type"], i["field"], i["description"], i["record_ids"], i["action_taken"]]
                   for i in issues]

    synthetic = ('<div class="banner"><b>Synthetic data.</b> This run used the <code>--synthetic</code> option. '
                 "Records are fictional and use reserved test domains that cannot receive mail.</div>"
                 if summary.get("synthetic") else "")
    meta = ""
    if manifest:
        meta = (f"<p class='sub'>Run <code>{escape(summary['run_id'])}</code> · tool v{escape(manifest.get('tool_version', ''))}"
                f" · input <code>{escape(manifest.get('input_file', ''))}</code>"
                f" · SHA-256 <code>{escape(manifest.get('input_sha256', ''))}</code></p>")
    limits = "".join(f"<li>{escape(x)}</li>" for x in summary["limits"])
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)}</title><style>{CSS}</style></head>
<body><main>
<h1>{escape(title)}</h1>{meta}{synthetic}
<div class="cards">{cards_html}</div>
<h2>QA status</h2><div class="bar">{segs}</div><div class="legend">{legend}</div>
<h2>Issues by type (records affected)</h2>{_table(["Issue type", "Records"], issue_rows)}
<h2>Email checks (syntax and domain format only)</h2>
{_table(["Syntax result", "Records"], syntax_rows)}
<h2>Email verification status (from external tools)</h2>
{_table(["Status", "Records"], verif_rows)}
<h2>Flags</h2>{_table(["Flag", "Records"], flag_rows) if flag_rows else "<p class='sub'>No flags.</p>"}
<h2>Issue log</h2>{_table(["ID", "Type", "Field", "Description", "Records", "Action"], detail_rows)}
<h2>What this does not check</h2><ul class="limits">{limits}</ul>
</main></body></html>
"""
