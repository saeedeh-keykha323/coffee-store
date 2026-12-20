import logging

from django.db import transaction
from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver

from apps.catalog.models import ProductImage, ProductVariant

logger = logging.getLogger(__name__)


@receiver(post_save, sender=ProductVariant)
def create_variant_stock(sender, instance, created, **kwargs):
    if created:
        from apps.inventory.models import Stock

        Stock.objects.get_or_create(variant=instance)


def _delete_if_unreferenced(storage, name):
    if not name:
        return

    def cleanup():
        if ProductImage.objects.filter(image=name).exists():
            return
        try:
            storage.delete(name)
        except Exception:
            logger.warning(
                "Failed to delete an unreferenced product image from storage."
            )

    transaction.on_commit(cleanup)


@receiver(pre_save, sender=ProductImage)
def remember_replaced_product_image(sender, instance, **kwargs):
    instance._previous_image_name = None
    if not instance.pk:
        return
    previous = sender.objects.filter(pk=instance.pk).only("image").first()
    current_file = instance.image
    current_name = getattr(current_file, "name", None)
    is_new_upload = bool(current_file) and not getattr(current_file, "_committed", True)
    if (
        previous
        and previous.image
        and (is_new_upload or previous.image.name != current_name)
    ):
        instance._previous_image_name = previous.image.name
        instance._previous_image_storage = previous.image.storage


@receiver(post_save, sender=ProductImage)
def cleanup_replaced_product_image(sender, instance, **kwargs):
    name = getattr(instance, "_previous_image_name", None)
    storage = getattr(instance, "_previous_image_storage", None)
    if name and storage:
        _delete_if_unreferenced(storage, name)


@receiver(post_delete, sender=ProductImage)
def cleanup_deleted_product_image(sender, instance, **kwargs):
    if instance.image:
        _delete_if_unreferenced(instance.image.storage, instance.image.name)
