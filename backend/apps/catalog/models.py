from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import F, Value
from django.db.models.functions import Mod
from django.db.models.lookups import Exact


class Category(models.Model):
    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(unique=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class Product(models.Model):
    class ProductType(models.TextChoices):
        COFFEE = "coffee", "Coffee"
        ACCESSORY = "accessory", "Accessory"

    category = models.ForeignKey(
        Category, on_delete=models.PROTECT, related_name="products"
    )
    name = models.CharField(max_length=200)
    slug = models.SlugField(unique=True)
    product_type = models.CharField(max_length=12, choices=ProductType.choices)
    description = models.TextField()
    origin = models.CharField(max_length=100, blank=True)
    region = models.CharField(max_length=100, blank=True)
    processing_method = models.CharField(max_length=100, blank=True)
    roast_level = models.CharField(max_length=50, blank=True)
    species = models.CharField(max_length=80, blank=True)
    tasting_notes = models.CharField(max_length=300, blank=True)
    material = models.CharField(max_length=100, blank=True)
    capacity = models.CharField(max_length=80, blank=True)
    dimensions = models.CharField(max_length=100, blank=True)
    compatibility = models.CharField(max_length=200, blank=True)
    is_active = models.BooleanField(default=True)
    is_featured = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(
                fields=["is_active", "created_at"],
                name="catalog_pro_is_acti_7e3d11_idx",
            ),
            models.Index(fields=["name"], name="catalog_pro_name_aa17f0_idx"),
        ]

    def __str__(self):
        return self.name


class ProductImage(models.Model):
    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name="images"
    )
    image = models.ImageField(upload_to="products/")
    alt_text = models.CharField(max_length=200, blank=True)
    is_primary = models.BooleanField(default=False)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["product"],
                condition=models.Q(is_primary=True),
                name="one_primary_image_per_product",
            )
        ]

    def clean(self):
        from django.core.exceptions import ValidationError
        from PIL import Image

        if not self.image:
            return
        try:
            if self.image.size > 5 * 1024 * 1024:
                raise ValidationError({"image": "Image must be 5 MB or smaller."})
        except ValidationError:
            raise
        except (OSError, ValueError):
            raise ValidationError({"image": "Image file could not be read."})
        import warnings

        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                self.image.seek(0)
                with Image.open(self.image) as image:
                    fmt = image.format
                    image.verify()
                if fmt not in {"JPEG", "PNG", "WEBP"}:
                    raise ValidationError(
                        {"image": "Only JPEG, PNG and WebP images are allowed."}
                    )
                extension = (
                    self.image.name.rsplit(".", 1)[-1].lower()
                    if "." in self.image.name
                    else ""
                )
                allowed_extensions = {
                    "JPEG": {"jpg", "jpeg"},
                    "PNG": {"png"},
                    "WEBP": {"webp"},
                }
                if extension not in allowed_extensions[fmt]:
                    raise ValidationError(
                        {
                            "image": "The file extension does not match its actual image format."
                        }
                    )
                self.image.seek(0)
                with Image.open(self.image) as decoded:
                    decoded.load()
                self.image.seek(0)
        except ValidationError:
            raise
        except (
            OSError,
            ValueError,
            SyntaxError,
            Image.DecompressionBombError,
            Image.DecompressionBombWarning,
        ):
            raise ValidationError({"image": "Invalid image file."})

    def save(self, *args, **kwargs):
        self.clean()
        return super().save(*args, **kwargs)


class ProductVariant(models.Model):
    product = models.ForeignKey(
        Product, on_delete=models.PROTECT, related_name="variants"
    )
    sku = models.CharField(max_length=64, unique=True)
    title = models.CharField(max_length=120)
    price_rial = models.PositiveBigIntegerField(validators=[MinValueValidator(0)])
    weight_grams = models.PositiveIntegerField(null=True, blank=True)
    option_label = models.CharField(max_length=100, blank=True)
    is_active = models.BooleanField(default=True)

    def clean(self):
        from django.core.exceptions import ValidationError

        from common.money import validate_rial_amount

        try:
            validate_rial_amount(self.price_rial)
        except ValueError as exc:
            raise ValidationError({"price_rial": str(exc)}) from exc

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(price_rial__gte=0)
                & Exact(Mod(F("price_rial"), Value(10)), Value(0)),
                name="variant_price_rial_valid",
            )
        ]

    def __str__(self):
        return f"{self.product.name} / {self.title}"
