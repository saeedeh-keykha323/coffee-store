import unittest

from common.money import rial_to_toman, validate_rial_amount


class FinancialRulesTests(unittest.TestCase):
    def test_rial_must_be_nonnegative_and_multiple_of_ten(self):
        self.assertEqual(validate_rial_amount(1250), 1250)
        for invalid in (1251, -10, True):
            with self.assertRaises(ValueError):
                validate_rial_amount(invalid)

    def test_rial_is_displayed_as_toman_without_float_math(self):
        self.assertEqual(rial_to_toman(12500), 1250)
