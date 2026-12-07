import unittest

from lead_qa import text


class TextTests(unittest.TestCase):
    def test_names(self):
        self.assertEqual(text.title_name("sarah"), "Sarah")
        self.assertEqual(text.title_name("KIM"), "Kim")
        self.assertEqual(text.title_name("o'neill"), "O'Neill")
        self.assertEqual(text.title_name("anne-marie"), "Anne-Marie")

    def test_mixed_case_names_untouched(self):
        self.assertEqual(text.title_name("McDonald"), "McDonald")
        self.assertEqual(text.title_name("DeShawn"), "DeShawn")

    def test_titles(self):
        self.assertEqual(text.title_job("head of operations"), "Head of Operations")
        self.assertEqual(text.title_job("  CTO"), "CTO")
        self.assertEqual(text.title_job("VP Sales"), "VP Sales")
        self.assertEqual(text.title_job("Marketing director"), "Marketing Director")
        self.assertEqual(text.title_job("E-commerce Manager"), "E-commerce Manager")
        self.assertEqual(text.title_job("Director, Claims"), "Director, Claims")
        self.assertEqual(text.title_job("SENIOR MARKETING MANAGER"), "Senior Marketing Manager")

    def test_company(self):
        self.assertEqual(text.clean_company("ACME ANALYTICS INC."), "Acme Analytics Inc")
        self.assertEqual(text.clean_company("Acme Analytics, Inc"), "Acme Analytics Inc")
        self.assertEqual(text.clean_company("  Brightfield Labs "), "Brightfield Labs")
        self.assertEqual(text.clean_company("Harlow & Finch"), "Harlow & Finch")
        self.assertEqual(text.clean_company(""), "")

    def test_website(self):
        self.assertEqual(text.clean_website("http://www.brightfield.example/"), "brightfield.example")
        self.assertEqual(text.clean_website("OAKRIDGE.EXAMPLE"), "oakridge.example")
        self.assertEqual(text.clean_website("https://Example.org/path?q=1#x"), "example.org")
        self.assertEqual(text.clean_website(""), "")

    def test_state_country(self):
        self.assertEqual(text.normalise_state("Colorado"), "CO")
        self.assertEqual(text.normalise_state("il"), "IL")
        self.assertEqual(text.normalise_state("Ontario"), "Ontario")  # never guessed
        self.assertEqual(text.normalise_country("U.S."), "United States")
        self.assertEqual(text.normalise_country("united states"), "United States")
        self.assertEqual(text.normalise_country("canada"), "Canada")
        self.assertEqual(text.normalise_country("DE"), "DE")  # unknown short code left alone

    def test_split_city_state(self):
        self.assertEqual(text.split_city_state("Austin, TX", ""), ("Austin", "TX", True))
        self.assertEqual(text.split_city_state("Austin", "TX"), ("Austin", "TX", False))
        self.assertEqual(text.split_city_state("Austin, TX", "TX"), ("Austin, TX", "TX", False))


if __name__ == "__main__":
    unittest.main()
