import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from lead_qa.audit import read_audit, sha256_file
from lead_qa.cli import main
from lead_qa.dashboard import render_dashboard
from lead_qa.pipeline import run_pipeline
from tests.common import RAW, ROOT, read_csv

ENRICH = ROOT / "examples" / "enrichment-example.csv"


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = Path(self.tmp.name) / "run"
        for stream in (contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO())):
            stream.__enter__()
            self.addCleanup(stream.__exit__, None, None, None)

    def test_full_run_creates_expected_files(self):
        self.assertEqual(main(["run", str(RAW), "--out", str(self.out), "--synthetic", "--run-id", "t1"]), 0)
        for name in ("cleaned.csv", "issues.csv", "audit_log.jsonl", "summary.json", "manifest.json", "dashboard.html"):
            self.assertTrue((self.out / name).exists(), name)
        self.assertEqual(len(read_csv(self.out / "cleaned.csv")), 18)

    def test_raw_input_preserved_byte_for_byte(self):
        main(["run", str(RAW), "--out", str(self.out), "--synthetic"])
        self.assertEqual((self.out / "raw" / RAW.name).read_bytes(), RAW.read_bytes())
        manifest = json.loads((self.out / "manifest.json").read_text())
        self.assertEqual(manifest["input_sha256"], sha256_file(RAW))
        self.assertEqual(main(["verify-run", str(self.out)]), 0)

    def test_verify_run_detects_tampering(self):
        main(["run", str(RAW), "--out", str(self.out), "--synthetic"])
        (self.out / "raw" / RAW.name).write_text("tampered", encoding="utf-8")
        self.assertEqual(main(["verify-run", str(self.out)]), 1)

    def test_run_directory_is_never_reused(self):
        main(["run", str(RAW), "--out", str(self.out), "--synthetic"])
        before = (self.out / "audit_log.jsonl").read_text()
        self.assertEqual(main(["run", str(RAW), "--out", str(self.out), "--synthetic"]), 2)
        self.assertEqual((self.out / "audit_log.jsonl").read_text(), before)

    def test_existing_run_directory_untouched_even_with_different_input_name(self):
        main(["run", str(RAW), "--out", str(self.out), "--synthetic"])
        other = Path(self.tmp.name) / "other-name.csv"
        other.write_bytes(RAW.read_bytes())
        files_before = sorted(p.name for p in self.out.rglob("*"))
        log_before = (self.out / "audit_log.jsonl").read_bytes()
        self.assertEqual(main(["run", str(other), "--out", str(self.out), "--synthetic"]), 2)
        self.assertEqual(sorted(p.name for p in self.out.rglob("*")), files_before)
        self.assertEqual((self.out / "audit_log.jsonl").read_bytes(), log_before)

    def test_input_file_is_not_modified(self):
        before = RAW.read_bytes()
        main(["run", str(RAW), "--out", str(self.out), "--synthetic"])
        self.assertEqual(RAW.read_bytes(), before)

    def test_audit_log_is_append_only_across_enrichment(self):
        main(["run", str(RAW), "--out", str(self.out), "--synthetic"])
        first = (self.out / "audit_log.jsonl").read_text()
        main(["enrich", str(self.out), str(ENRICH), "--today", "2026-12-08"])
        second = (self.out / "audit_log.jsonl").read_text()
        self.assertTrue(second.startswith(first))
        self.assertGreater(len(second), len(first))
        stages = {e["stage"] for e in read_audit(self.out / "audit_log.jsonl")}
        self.assertEqual(stages, {"clean", "enrich"})

    def test_enrichment_input_preserved_and_outputs_written(self):
        main(["run", str(RAW), "--out", str(self.out), "--synthetic"])
        main(["enrich", str(self.out), str(ENRICH), "--today", "2026-12-08"])
        self.assertEqual(len(list((self.out / "raw").glob("enrichment-*"))), 1)
        for name in ("enriched.csv", "enrichment_issues.csv", "dashboard.enriched.html", "summary.enriched.json"):
            self.assertTrue((self.out / name).exists(), name)
        issues = read_csv(self.out / "enrichment_issues.csv")
        self.assertEqual({i["issue_type"] for i in issues}, {"Missing provenance", "Conflicting email", "Unknown record_id"})

    def test_map_command_writes_import_and_rejected_files(self):
        main(["run", str(RAW), "--out", str(self.out), "--synthetic"])
        self.assertEqual(main(["map", str(self.out), "--target", "hubspot"]), 0)
        self.assertEqual(len(read_csv(self.out / "crm_hubspot.csv")), 10)
        self.assertEqual(len(read_csv(self.out / "crm_hubspot_rejected.csv")), 8)

    def test_module_entry_point_runs(self):
        proc = subprocess.run([sys.executable, "-m", "lead_qa", "check-email", "a@acme.org"],
                              cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["syntax"], "valid")

    def test_missing_input_file_is_clean_error(self):
        self.assertEqual(main(["run", str(Path(self.tmp.name) / "nope.csv"), "--out", str(self.out)]), 2)


class DashboardTests(unittest.TestCase):
    def test_no_personal_data_in_dashboard(self):
        res = run_pipeline(RAW.read_bytes(), synthetic=True, run_id="t")
        rows = [{"issue_id": "I01", "issue_type": i.issue_type, "field": i.field, "description": i.description,
                 "record_ids": "; ".join(i.record_ids), "action_taken": i.action} for i in res.issues]
        html = render_dashboard(res.summary, rows, {"tool_version": "x", "input_file": "f.csv", "input_sha256": "abc"})
        for needle in ("sarah.kim", "Brightfield", "daniel.price", "Rita"):
            self.assertNotIn(needle, html)
        self.assertIn("Synthetic data", html)
        self.assertIn("Content-Security-Policy", html)
        self.assertNotIn("<script", html.lower())
        self.assertNotIn("http://", html)
        self.assertNotIn("https://", html)

    def test_html_in_data_is_escaped(self):
        res = run_pipeline(RAW.read_bytes(), synthetic=True, run_id="<script>alert(1)</script>")
        evil = [{"issue_id": "I01", "issue_type": "<img src=x onerror=alert(1)>", "field": "f",
                 "description": "<b>d</b>", "record_ids": "R1", "action_taken": "a"}]
        html = render_dashboard(res.summary, evil, {"tool_version": "1", "input_file": "<i>f</i>", "input_sha256": "x"})
        self.assertNotIn("<img src=x", html)
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertIn("&lt;img src=x onerror=alert(1)&gt;", html)


if __name__ == "__main__":
    unittest.main()
