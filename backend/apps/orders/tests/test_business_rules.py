import unittest

from common.domain_rules import (
    MAX_CART_QUANTITY,
    PAYMENT_RECONCILIATION_DELAYS_MINUTES,
    can_release_inventory,
    normalize_digits,
    validate_quantity,
)


class DomainRuleTests(unittest.TestCase):
    def test_cart_quantity_is_bounded(self):
        self.assertEqual(validate_quantity(1), 1)
        self.assertEqual(validate_quantity(10), 10)
        for value in (0, 11, -1, True, 1.5, "2"):
            with self.assertRaises(ValueError):
                validate_quantity(value)
        self.assertEqual(MAX_CART_QUANTITY, 10)

    def test_inventory_is_not_released_for_unknown_payment(self):
        self.assertFalse(can_release_inventory(["reconciliation_required"]))
        self.assertFalse(can_release_inventory(["awaiting_customer"]))
        self.assertTrue(can_release_inventory(["failed"]))
        self.assertTrue(can_release_inventory([]))

    def test_reconciliation_schedule_is_exact(self):
        self.assertEqual(PAYMENT_RECONCILIATION_DELAYS_MINUTES[:3], (0, 1, 5))
        self.assertEqual(PAYMENT_RECONCILIATION_DELAYS_MINUTES[3], 15)
        self.assertEqual(PAYMENT_RECONCILIATION_DELAYS_MINUTES[4], 30)

    def test_normalize_digits_supports_persian_and_arabic(self):
        self.assertEqual(normalize_digits("۱۲۳٤٥"), "12345")


class LifecycleRuleTests(unittest.TestCase):
    def test_order_transition_matrix_rejects_reactivation_and_early_processing(self):
        from common.domain_rules import is_order_transition_allowed

        self.assertTrue(
            is_order_transition_allowed(
                "pending_payment", "processing", payment_verified=True
            )
        )
        self.assertFalse(
            is_order_transition_allowed(
                "pending_payment", "processing", payment_verified=False
            )
        )
        self.assertFalse(
            is_order_transition_allowed("expired", "processing", payment_verified=True)
        )
        self.assertFalse(
            is_order_transition_allowed(
                "cancelled", "pending_payment", payment_verified=False
            )
        )
        self.assertTrue(
            is_order_transition_allowed("shipped", "delivered", payment_verified=True)
        )
        self.assertFalse(
            is_order_transition_allowed(
                "processing", "cancelled", payment_verified=True
            )
        )

    def test_payment_attempt_cap_is_three(self):
        from common.domain_rules import (
            MAX_PAYMENT_ATTEMPTS,
            validate_payment_attempt_number,
        )

        self.assertEqual(MAX_PAYMENT_ATTEMPTS, 3)
        self.assertTrue(validate_payment_attempt_number(3))
        self.assertFalse(validate_payment_attempt_number(4))


if __name__ == "__main__":
    unittest.main()
