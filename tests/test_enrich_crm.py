import unittest
from datetime import date

from lead_qa.crm import map_rows
from lead_qa.enrich import enrich
from lead_qa.pipeline import run_pipeline
from tests.common import RAW

TODAY = date(2026, 12, 8)
GOOD = {"email_source_type": "Company website", "email_source_date": "2026-12-01"}


def cleaned():
    return [dict(r) for r in run_pipeline(RAW.read_bytes(), synthetic=True, run_id="t").records]


def by_id(rows, rid):
    return next(r for r in rows if r["record_id"] == rid)


def run(enr):
    return enrich(cleaned(), enr, "t", True, TODAY)


class EnrichTests(unittest.TestCase):
    def test_fills_missing_email_with_provenance_and_recomputes_status(self):
        rows, issues, audit = run([dict(record_id="C05", email="Lena.Ortiz@bluepeak.example", **GOOD)])
        r = by_id(rows, "C05")
        self.assertEqual(r["email"], "lena.ortiz@bluepeak.example")
        self.assertEqual((r["email_source_type"], r["email_source_date"]), ("Company website", "2026-12-01"))
        self.assertEqual(r["email_verification_status"], "Not checked")
        self.assertEqual(r["qa_status"], "Ready")
        self.assertEqual(issues, [])
        self.assertTrue(any(a["field"] == "email" and a["before"] == "" for a in audit))

    def test_missing_provenance_is_rejected(self):
        rows, issues, _ = run([dict(record_id="C05", email="lena.ortiz@bluepeak.example")])
        self.assertEqual(by_id(rows, "C05")["email"], "")
        self.assertEqual(issues[0]["issue_type"], "Missing provenance")

    def test_future_or_malformed_dates_rejected(self):
        for bad in ("2027-01-01", "08/12/2026", "2026-13-40", ""):
            with self.subTest(bad=bad):
                rows, issues, _ = run([dict(record_id="C05", email="lena.ortiz@bluepeak.example",
                                            email_source_type="Manual research", email_source_date=bad)])
                self.assertEqual(by_id(rows, "C05")["email"], "")
                self.assertEqual(len(issues), 1)

    def test_invalid_enriched_email_rejected(self):
        rows, issues, _ = run([dict(record_id="C05", email="not-an-email", **GOOD)])
        self.assertEqual(by_id(rows, "C05")["email"], "")
        self.assertEqual(issues[0]["issue_type"], "Invalid email format")

    def test_conflict_keeps_existing_and_flags_review(self):
        rows, issues, _ = run([dict(record_id="C03", email="someone.else@acmeanalytics.example", **GOOD)])
        r = by_id(rows, "C03")
        self.assertEqual(r["email"], "rita.gomez@acmeanalytics.example")
        self.assertEqual(r["qa_status"], "Needs review")
        self.assertEqual(issues[0]["issue_type"], "Conflicting email")

    def test_unknown_record_id_skipped(self):
        _, issues, _ = run([dict(record_id="C99", email="a@acme.org", **GOOD)])
        self.assertEqual(issues[0]["issue_type"], "Unknown record_id")

    def test_verification_needs_tool_and_date(self):
        rows, issues, _ = run([dict(record_id="C01", email_verification_status="Verified")])
        self.assertEqual(by_id(rows, "C01")["email_verification_status"], "Not checked")
        self.assertEqual(issues[0]["issue_type"], "Missing provenance")

    def test_verification_recorded_with_tool_and_date(self):
        rows, issues, _ = run([dict(record_id="C01", email_verification_status="Catch-all / Uncertain",
                                    email_verification_tool="ExampleVerifier", email_verification_date="2026-12-07")])
        r = by_id(rows, "C01")
        self.assertEqual((r["email_verification_status"], r["email_verification_tool"], r["email_verification_date"]),
                         ("Catch-all / Uncertain", "ExampleVerifier", "2026-12-07"))
        self.assertEqual(issues, [])

    def test_unknown_verification_status_rejected(self):
        _, issues, _ = run([dict(record_id="C01", email_verification_status="Deliverable",
                                 email_verification_tool="T", email_verification_date="2026-12-07")])
        self.assertEqual(issues[0]["issue_type"], "Unknown verification status")

    def test_invalid_verification_moves_record_to_research(self):
        rows, _, _ = run([dict(record_id="C01", email_verification_status="Invalid",
                               email_verification_tool="T", email_verification_date="2026-12-07")])
        self.assertEqual(by_id(rows, "C01")["qa_status"], "Needs research")

    def test_phone_sourced_vs_checked(self):
        base = dict(record_id="C01", phone="+1 555 0100", phone_source_type="Company website", phone_source_date="2026-12-01")
        rows, _, _ = run([base])
        self.assertEqual(by_id(rows, "C01")["phone_status"], "Sourced")
        rows, _, _ = run([dict(base, phone_check_tool="Dialer", phone_check_date="2026-12-02")])
        self.assertEqual(by_id(rows, "C01")["phone_status"], "Checked")

    def test_bad_phone_rejected(self):
        _, issues, _ = run([dict(record_id="C01", phone="call me", phone_source_type="x", phone_source_date="2026-12-01")])
        self.assertEqual(issues[0]["issue_type"], "Invalid phone format")

    def test_inputs_not_mutated(self):
        before = cleaned()
        snapshot = [dict(r) for r in before]
        enrich(before, [dict(record_id="C05", email="lena.ortiz@bluepeak.example", **GOOD)], "t", True, TODAY)
        self.assertEqual(before, snapshot)


class CrmTests(unittest.TestCase):
    def setUp(self):
        self.rows, _, _ = run([])

    def test_default_exports_only_ready(self):
        _, mapped, rejected = map_rows(self.rows, "hubspot")
        self.assertEqual(len(mapped), 10)
        self.assertEqual(len(rejected), 8)
        self.assertTrue(all(r["reason"] for r in rejected))

    def test_all_includes_everything_that_meets_required_fields(self):
        _, mapped, rejected = map_rows(self.rows, "hubspot", include="all")
        no_email = sum(1 for r in self.rows if not r["email"])
        self.assertEqual(len(rejected), no_email)
        self.assertEqual(len(mapped) + len(rejected), 18)

    def test_salesforce_requires_lastname_and_company(self):
        _, mapped, rejected = map_rows(self.rows, "salesforce", include="all")
        self.assertTrue(all(m["LastName"] and m["Company"] for m in mapped))
        self.assertTrue(any("last_name" in r["reason"] for r in rejected))

    def test_headers_and_custom_toggle(self):
        h, _, _ = map_rows(self.rows, "salesforce")
        self.assertIn("Email_Verification_Status__c", h)
        h2, _, _ = map_rows(self.rows, "salesforce", custom=False)
        self.assertNotIn("Email_Verification_Status__c", h2)
        self.assertIn("LastName", h2)

    def test_invalid_verified_email_never_exported(self):
        rows, _, _ = run([dict(record_id="C01", email_verification_status="Invalid",
                               email_verification_tool="T", email_verification_date="2026-12-07")])
        _, mapped, rejected = map_rows(rows, "hubspot", include="all")
        self.assertTrue(all(m["Email"] != "sarah.kim@brightfield.example" for m in mapped))
        self.assertIn("C01", {r["record_id"] for r in rejected})

    def test_unknown_target(self):
        with self.assertRaises(KeyError):
            map_rows(self.rows, "nope")


if __name__ == "__main__":
    unittest.main()
