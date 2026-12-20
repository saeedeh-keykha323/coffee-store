import unittest

from apps.accounts.validators import normalize_iranian_mobile


class MobileNormalizationTests(unittest.TestCase):
    def test_normalizes_local_and_persian_digits(self):
        self.assertEqual(normalize_iranian_mobile("۰۹۱۲۱۲۳۴۵۶۷"), "+989121234567")
        self.assertEqual(normalize_iranian_mobile("09121234567"), "+989121234567")

    def test_rejects_invalid_mobile(self):
        with self.assertRaises(ValueError):
            normalize_iranian_mobile("12345")
