from django.db import IntegrityError, transaction
from django.test import TestCase

from apps.shipping.models import ShippingConfiguration
from apps.shipping.services.configuration import set_shipping_fee


class ShippingConfigurationTests(TestCase):
    def test_fee_service_updates_the_single_configured_record(self):
        first = set_shipping_fee(fee_rial=20_000)
        second = set_shipping_fee(fee_rial=30_000)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(
            ShippingConfiguration.objects.filter(is_configured=True).count(), 1
        )
        self.assertEqual(second.fee_rial, 30_000)

    def test_database_rejects_a_second_configured_record(self):
        ShippingConfiguration.objects.create(fee_rial=20_000, is_configured=True)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                ShippingConfiguration.objects.create(
                    fee_rial=30_000, is_configured=True
                )

    def test_shipping_fee_rejects_non_multiple_of_ten_rial(self):
        with self.assertRaises(ValueError):
            set_shipping_fee(fee_rial=20_001)

    def test_database_rejects_non_multiple_of_ten_rial(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                ShippingConfiguration.objects.create(
                    fee_rial=20_001, is_configured=False
                )
