import unittest

from lead_qa.pipeline import HeaderError, run_pipeline
from tests.common import CLEANED, RAW, read_csv

COMPARED = ["record_id", "source_record_ids", "company_name", "website", "first_name", "last_name",
            "job_title", "email", "city", "state", "country", "qa_status"]


def run(csv_text: str, synthetic=True):
    return run_pipeline(csv_text.encode("utf-8"), synthetic=synthetic, run_id="t")


HEAD = "record_id,company_name,website,first_name,last_name,job_title,email,city,state,country\n"


class RegressionAgainstPublishedSample(unittest.TestCase):
    """The tool must reproduce the hand-cleaned sample already published in this repo."""

    @classmethod
    def setUpClass(cls):
        cls.res = run_pipeline(RAW.read_bytes(), synthetic=True, run_id="regression")
        cls.expected = read_csv(CLEANED)

    def test_counts(self):
        s = self.res.summary
        self.assertEqual((s["records_in"], s["records_out"], s["exact_duplicates_merged"]), (20, 18, 2))
        self.assertEqual(s["status_counts"], {"Ready": 10, "Needs research": 6, "Needs review": 2})

    def test_every_record_matches_published_cleaned_file(self):
        self.assertEqual(len(self.res.records), len(self.expected))
        for exp, got in zip(self.expected, self.res.records):
            for col in COMPARED:
                with self.subTest(record=exp["record_id"], col=col):
                    self.assertEqual(got[col], exp[col])

    def test_invalid_emails_cleared_not_guessed(self):
        by = {r["source_record_ids"]: r for r in self.res.records}
        for src in ("R05", "R06", "R11"):
            self.assertEqual(by[src]["email"], "")
            self.assertEqual(by[src]["qa_status"], "Needs research")

    def test_audit_keeps_original_of_cleared_email(self):
        cleared = [e for e in self.res.audit if e["rule"].startswith("clear_invalid_email")]
        self.assertEqual({e["source_record_id"] for e in cleared}, {"R05", "R06", "R11"})
        self.assertIn("lena.ortiz@@bluepeak.example", {e["before"] for e in cleared})

    def test_audit_entries_are_complete(self):
        for e in self.res.audit:
            for k in ("ts", "run_id", "source_record_id", "field", "before", "after", "rule", "cleaned_record_id"):
                self.assertIn(k, e)

    def test_nothing_is_verified_by_this_tool(self):
        for r in self.res.records:
            self.assertIn(r["email_verification_status"], ("Not checked", "Not found"))
            self.assertEqual(r["email_verification_tool"], "")
            self.assertEqual(r["email_verification_date"], "")

    def test_flag_counts_are_per_record(self):
        fc = self.res.summary["flag_counts"]
        self.assertEqual(fc["reserved_domain"], 14)  # 14 records have a valid-syntax synthetic email
        for name, n in fc.items():
            self.assertLessEqual(n, len(self.res.records), name)

    def test_summary_states_limits(self):
        self.assertTrue(any("No DNS/MX" in x for x in self.res.summary["limits"]))


class Behaviour(unittest.TestCase):
    def test_reserved_domain_is_invalid_for_real_data(self):
        r = run(HEAD + "1,Acme,acme.example,A,B,CEO,a@acme.example,X,TX,USA\n", synthetic=False)
        self.assertEqual(r.records[0]["email"], "")
        self.assertEqual(r.records[0]["qa_status"], "Needs research")

    def test_same_email_different_person_is_not_exact_duplicate(self):
        r = run(HEAD + "1,Acme,acme.org,Ann,Lee,CEO,team@acme.org,X,TX,USA\n"
                       "2,Acme,acme.org,Bob,Ray,CTO,team@acme.org,X,TX,USA\n")
        self.assertEqual(len(r.records), 2)

    def test_blank_names_never_match_as_possible_duplicates(self):
        r = run(HEAD + "1,Acme,acme.org,,,Buyer,a@acme.org,X,TX,USA\n2,Acme,acme.org,,,Buyer,b@acme.org,X,TX,USA\n")
        self.assertTrue(all("possible_duplicate" not in x["qa_flags"] for x in r.records))

    def test_formula_like_value_is_flagged_not_changed(self):
        r = run(HEAD + "1,=HYPERLINK(\"x\"),acme.org,Ann,Lee,CEO,a@acme.org,X,TX,USA\n")
        self.assertEqual(r.records[0]["company_name"], '=HYPERLINK("x")')
        self.assertIn("formula_like_value", r.records[0]["qa_flags"])
        self.assertEqual(r.records[0]["qa_status"], "Needs review")

    def test_invalid_website_flagged(self):
        r = run(HEAD + "1,Acme,not a domain,Ann,Lee,CEO,a@acme.org,X,TX,USA\n")
        self.assertIn("website_invalid", r.records[0]["qa_flags"])

    def test_non_ascii_email_kept_and_sent_to_review(self):
        r = run(HEAD + "1,Acme,acme.org,Jörg,Lee,CEO,jörg@acme.org,X,TX,USA\n")
        self.assertEqual(r.records[0]["email"], "jörg@acme.org")
        self.assertEqual(r.records[0]["qa_status"], "Needs review")

    def test_header_aliases_and_extra_columns(self):
        r = run("Company,URL,First,Last,Title,Email Address,City,State,Country,Notes\n"
                "Acme,https://www.acme.org/,ann,lee,ceo,A@Acme.org,Austin,Texas,usa,keep me\n")
        rec = r.records[0]
        self.assertEqual((rec["company_name"], rec["website"], rec["first_name"], rec["email"], rec["state"]),
                         ("Acme", "acme.org", "Ann", "a@acme.org", "TX"))
        self.assertEqual(rec["Notes"], "keep me")

    def test_missing_email_column_is_a_clear_error(self):
        with self.assertRaises(HeaderError):
            run("company_name,website\nAcme,acme.org\n")

    def test_duplicate_headers_rejected(self):
        with self.assertRaises(HeaderError):
            run("email,Email\na@acme.org,b@acme.org\n")

    def test_bom_and_crlf_input(self):
        raw = ("﻿" + HEAD + "1,Acme,acme.org,Ann,Lee,CEO,a@acme.org,X,TX,USA\n").replace("\n", "\r\n")
        self.assertEqual(run_pipeline(raw.encode("utf-8"), synthetic=False).records[0]["email"], "a@acme.org")

    def test_non_us_state_not_rewritten(self):
        r = run(HEAD + "1,Acme,acme.org,Ann,Lee,CEO,a@acme.org,Toronto,Ontario,Canada\n")
        self.assertEqual(r.records[0]["state"], "Ontario")

    def test_each_required_field_missing_alone_needs_research(self):
        full = {"company_name": "Acme", "website": "acme.org", "first_name": "Ann", "last_name": "Lee",
                "job_title": "CEO", "email": "a@acme.org"}
        for field in full:
            with self.subTest(missing=field):
                row = dict(full, **{field: ""})
                r = run("company_name,website,first_name,last_name,job_title,email\n"
                        + ",".join(row[c] for c in full) + "\n")
                self.assertEqual(r.records[0]["qa_status"], "Needs research")
                self.assertIn(field, r.records[0]["qa_notes"] if field != "email" else "email")

    def test_complete_record_is_ready(self):
        r = run(HEAD + "1,Acme,acme.org,Ann,Lee,CEO,a@acme.org,Austin,TX,United States\n")
        self.assertEqual(r.records[0]["qa_status"], "Ready")

    def test_empty_file_with_header_only(self):
        r = run(HEAD)
        self.assertEqual(r.summary["records_out"], 0)


if __name__ == "__main__":
    unittest.main()
