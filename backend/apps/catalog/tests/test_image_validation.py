from io import BytesIO
from tempfile import TemporaryDirectory

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from PIL import Image

from apps.catalog.models import Category, Product, ProductImage


def png_bytes():
    output = BytesIO()
    Image.new("RGB", (2, 2), color=(120, 80, 40)).save(output, format="PNG")
    return output.getvalue()


class ProductImageValidationTests(TestCase):
    def setUp(self):
        category = Category.objects.create(name="Coffee Images", slug="coffee-images")
        self.product = Product.objects.create(
            category=category,
            name="Image Product",
            slug="image-product",
            product_type=Product.ProductType.COFFEE,
            description="Test",
        )

    def test_actual_image_content_is_accepted_even_if_browser_mime_is_wrong(self):
        with (
            TemporaryDirectory() as media_root,
            override_settings(MEDIA_ROOT=media_root),
        ):
            uploaded = SimpleUploadedFile(
                "coffee.png", png_bytes(), content_type="text/plain"
            )
            image = ProductImage.objects.create(product=self.product, image=uploaded)
            self.assertTrue(image.image.name.endswith(".png"))

    def test_files_over_five_megabytes_are_rejected(self):
        with (
            TemporaryDirectory() as media_root,
            override_settings(MEDIA_ROOT=media_root),
        ):
            uploaded = SimpleUploadedFile(
                "large.png", b"x" * (5 * 1024 * 1024 + 1), content_type="image/png"
            )
            image = ProductImage(product=self.product, image=uploaded)
            with self.assertRaises(ValidationError):
                image.save()

    def test_corrupt_image_is_rejected_on_direct_model_save(self):
        with (
            TemporaryDirectory() as media_root,
            override_settings(MEDIA_ROOT=media_root),
        ):
            uploaded = SimpleUploadedFile(
                "coffee.png", b"not-an-image", content_type="image/png"
            )
            image = ProductImage(product=self.product, image=uploaded)
            with self.assertRaises(ValidationError):
                image.save()

    def test_mismatched_extension_is_rejected(self):
        with (
            TemporaryDirectory() as media_root,
            override_settings(MEDIA_ROOT=media_root),
        ):
            uploaded = SimpleUploadedFile(
                "coffee.jpg", png_bytes(), content_type="image/jpeg"
            )
            image = ProductImage(product=self.product, image=uploaded)
            with self.assertRaises(ValidationError):
                image.save()

    def test_replaced_file_is_cleaned_after_commit(self):
        with (
            TemporaryDirectory() as media_root,
            override_settings(MEDIA_ROOT=media_root),
        ):
            image = ProductImage.objects.create(
                product=self.product,
                image=SimpleUploadedFile(
                    "coffee.png", png_bytes(), content_type="image/png"
                ),
            )
            old_name = image.image.name
            # A second valid image is generated with different pixel content.
            output = BytesIO()
            Image.new("RGB", (3, 3), color=(10, 20, 30)).save(output, format="PNG")
            image.image = SimpleUploadedFile(
                "coffee.png", output.getvalue(), content_type="image/png"
            )
            with self.captureOnCommitCallbacks(execute=True):
                image.save()
            self.assertFalse(image.image.storage.exists(old_name))
            self.assertTrue(image.image.storage.exists(image.image.name))

    def test_shared_storage_object_is_not_deleted_while_referenced(self):
        with (
            TemporaryDirectory() as media_root,
            override_settings(MEDIA_ROOT=media_root),
        ):
            first = ProductImage.objects.create(
                product=self.product,
                image=SimpleUploadedFile(
                    "shared.png", png_bytes(), content_type="image/png"
                ),
            )
            stored_name = first.image.name
            second = ProductImage(product=self.product, image=stored_name)
            second.save()
            with self.captureOnCommitCallbacks(execute=True):
                first.delete()
            self.assertTrue(second.image.storage.exists(stored_name))
            with self.captureOnCommitCallbacks(execute=True):
                second.delete()
            self.assertFalse(second.image.storage.exists(stored_name))

    def test_unsupported_actual_format_is_rejected(self):
        output = BytesIO()
        Image.new("RGB", (2, 2)).save(output, format="GIF")
        with (
            TemporaryDirectory() as media_root,
            override_settings(MEDIA_ROOT=media_root),
        ):
            uploaded = SimpleUploadedFile(
                "coffee.gif", output.getvalue(), content_type="image/gif"
            )
            image = ProductImage(product=self.product, image=uploaded)
            with self.assertRaises(ValidationError):
                image.save()
