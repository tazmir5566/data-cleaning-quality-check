import unittest

from lead_qa.email_checks import check_email, domain_problem


class EmailSyntaxTests(unittest.TestCase):
    def test_valid_addresses(self):
        for a in ["a@acme.org", "first.last@sub.acme.co.uk", "x+tag@acme.io",
                  "o'brien@acme.com", "a_b-c@my-domain.com", "u@xn--bcher-kva.acme.net"]:
            with self.subTest(a=a):
                self.assertEqual(check_email(a).syntax, "valid", a)

    def test_invalid_addresses_have_reasons(self):
        cases = {
            "": "missing",
            "plainaddress": "invalid",
            "lena.ortiz@@bluepeak.example": "invalid",
            "mark.chen@bluepeak": "invalid",
            "julia reyes@stonebrook.example": "invalid",
            ".lead@acme.org": "invalid",
            "trail.@acme.org": "invalid",
            "dou..ble@acme.org": "invalid",
            "@acme.org": "invalid",
            "a@-bad.acme.org": "invalid",
            "a@bad-.acme.org": "invalid",
            "a@exa_mple.org": "invalid",
            "a@example.c": "invalid",
            "a@acme.org.": "invalid",
            "a@[127.0.0.1]": "invalid",
            ("x" * 65) + "@acme.org": "invalid",
            "a@" + ("x" * 64) + ".org": "invalid",
        }
        for addr, syntax in cases.items():
            with self.subTest(addr=addr[:30]):
                r = check_email(addr)
                self.assertEqual(r.syntax, syntax)
                self.assertTrue(r.reason)

    def test_specific_reasons(self):
        self.assertEqual(check_email("a@@b.org").reason, "multiple_at")
        self.assertEqual(check_email("a@b").reason, "domain_missing_tld")
        self.assertEqual(check_email("a b@c.org").reason, "contains_whitespace")
        self.assertEqual(check_email("abc.org").reason, "missing_at")

    def test_non_ascii_not_rejected(self):
        r = check_email("jörg@acme.org")
        self.assertEqual(r.syntax, "non_ascii")
        self.assertIn("non_ascii_unchecked", r.flags)

    def test_domain_problem(self):
        self.assertEqual(domain_problem("acme.org"), "")
        self.assertNotEqual(domain_problem("localhost"), "")
        self.assertNotEqual(domain_problem("a..b.org"), "")


class EmailFlagTests(unittest.TestCase):
    def test_reserved_domains_invalid_unless_synthetic(self):
        self.assertEqual(check_email("a@acme.example").reason, "reserved_domain")
        self.assertEqual(check_email("a@example.com").reason, "reserved_domain")
        self.assertEqual(check_email("a@mail.example.org").reason, "reserved_domain")
        r = check_email("a@acme.example", synthetic=True)
        self.assertEqual(r.syntax, "valid")
        self.assertIn("reserved_domain", r.flags)

    def test_role_based(self):
        self.assertIn("role_based", check_email("info@acme.org").flags)
        self.assertIn("role_based", check_email("Sales+eu@acme.org").flags)
        self.assertNotIn("role_based", check_email("jane@acme.org").flags)

    def test_free_mail_style(self):
        self.assertIn("free_mail_style", check_email("a@gmail.com").flags)
        self.assertIn("free_mail_style", check_email("a@gmail.example", synthetic=True).flags)
        self.assertIn("free_mail_style", check_email("a@yahoo.co.uk").flags)
        self.assertNotIn("free_mail_style", check_email("a@live.acme.com").flags)

    def test_domain_vs_website(self):
        self.assertNotIn("domain_differs_from_website", check_email("a@acme.com", "acme.com").flags)
        self.assertNotIn("domain_differs_from_website", check_email("a@mail.acme.com", "acme.com").flags)
        self.assertIn("domain_differs_from_website", check_email("a@other.com", "acme.com").flags)
        self.assertNotIn("domain_differs_from_website", check_email("a@gmail.com", "acme.com").flags)
        self.assertNotIn("domain_differs_from_website", check_email("a@acme.com", "").flags)


if __name__ == "__main__":
    unittest.main()
