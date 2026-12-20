from django.db import IntegrityError, transaction

from apps.shipping.models import ShippingConfiguration
from common.money import validate_rial_amount


@transaction.atomic
def set_shipping_fee(*, fee_rial: int) -> ShippingConfiguration:
    """Create or update the one authoritative configured shipping fee."""
    validate_rial_amount(fee_rial)
    config = (
        ShippingConfiguration.objects.select_for_update()
        .filter(is_configured=True)
        .first()
    )
    if config:
        config.fee_rial = fee_rial
        config.save(update_fields=["fee_rial", "updated_at"])
        return config

    try:
        # The savepoint lets a concurrent administrator win the conditional
        # unique constraint without leaving the surrounding transaction broken.
        with transaction.atomic():
            return ShippingConfiguration.objects.create(
                fee_rial=fee_rial, is_configured=True
            )
    except IntegrityError:
        config = ShippingConfiguration.objects.select_for_update().get(
            is_configured=True
        )
        config.fee_rial = fee_rial
        config.save(update_fields=["fee_rial", "updated_at"])
        return config
