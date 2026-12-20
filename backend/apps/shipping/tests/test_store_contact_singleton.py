from django.db import IntegrityError, transaction
from django.test import TestCase

from apps.shipping.models import StoreContactSettings


class StoreContactSingletonTests(TestCase):
    def test_only_one_store_contact_record_can_exist(self):
        StoreContactSettings.objects.create(phone="+989123456789")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                StoreContactSettings.objects.create(email="support@example.test")

    def test_singleton_key_cannot_be_changed_to_allow_a_second_record(self):
        settings = StoreContactSettings.objects.create(phone="+989123456789")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                StoreContactSettings.objects.filter(pk=settings.pk).update(
                    singleton_key=2
                )

    def test_existing_record_can_be_updated(self):
        settings = StoreContactSettings.objects.create(phone="+989123456789")
        settings.address = "Tehran"
        settings.save(update_fields=["address"])
        self.assertEqual(StoreContactSettings.objects.count(), 1)
        self.assertEqual(StoreContactSettings.objects.get().address, "Tehran")


from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from django.db import close_old_connections, connections
from django.test import TransactionTestCase


class StoreContactSingletonConcurrencyTests(TransactionTestCase):
    reset_sequences = True

    def test_concurrent_direct_orm_creates_leave_exactly_one_record(self):
        barrier = Barrier(2)

        def create(phone):
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                try:
                    StoreContactSettings.objects.create(phone=phone)
                    return "created"
                except IntegrityError:
                    return "conflict"
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as executor:
            outcomes = [
                future.result(timeout=20)
                for future in (
                    executor.submit(create, "+989123456701"),
                    executor.submit(create, "+989123456702"),
                )
            ]

        self.assertCountEqual(outcomes, ["created", "conflict"])
        self.assertEqual(StoreContactSettings.objects.count(), 1)


class ShippingConfigurationSingletonConcurrencyTests(TransactionTestCase):
    reset_sequences = True

    def test_concurrent_configuration_updates_leave_one_authoritative_row(self):
        from apps.shipping.models import ShippingConfiguration
        from apps.shipping.services.configuration import set_shipping_fee

        barrier = Barrier(2)

        def configure(fee):
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                return set_shipping_fee(fee_rial=fee).pk
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as executor:
            ids = [
                future.result(timeout=20)
                for future in (
                    executor.submit(configure, 20000),
                    executor.submit(configure, 30000),
                )
            ]

        self.assertEqual(ids[0], ids[1])
        self.assertEqual(
            ShippingConfiguration.objects.filter(is_configured=True).count(), 1
        )
