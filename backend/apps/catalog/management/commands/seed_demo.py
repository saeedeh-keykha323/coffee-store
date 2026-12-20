"""Local demo dataset. Never run on a real store database."""

from pathlib import Path

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.accounts.models import User, Address
from apps.catalog.models import (
    Category,
    Product,
    ProductVariant,
    ProductImage,
)
from apps.cart.models import Cart, CartItem
from apps.inventory.models import Stock
from apps.inventory.services.stock import adjust_stock
from apps.orders.models import Order
from apps.orders.services.checkout import create_order
from apps.orders.services.lifecycle import transition_order
from apps.payments.models import PaymentAttempt
from apps.payments.services.payments import apply_verified_result
from apps.shipping.models import ShippingConfiguration, Shipment


# ============================================================
# DEMO CUSTOMER PASSWORD
# ============================================================

DEMO_PASSWORD = "DemoCoffee@123"


# ============================================================
# CATEGORIES
# ============================================================

CATEGORIES = [
    ("coffee-beans", "دانه قهوه"),
    ("ground-coffee", "قهوه آسیاب‌شده"),
    ("espresso", "ترکیب اسپرسو"),
    ("filter-coffee", "قهوه فیلتری"),
]


# ============================================================
# PRODUCTS
# ============================================================

PRODUCTS = [
    (
        "colombia",
        0,
        "قهوه کلمبیا",
        "کلمبیا",
        "متوسط",
        "عربیکا",
        "شکلات، کارامل",
        420000,
    ),
    (
        "brazil",
        0,
        "قهوه برزیل",
        "برزیل",
        "متوسط",
        "عربیکا",
        "فندق، شکلات",
        360000,
    ),
    (
        "ethiopia",
        0,
        "قهوه اتیوپی",
        "اتیوپی",
        "روشن",
        "عربیکا",
        "مرکبات، گل",
        510000,
    ),
    (
        "vietnam",
        0,
        "قهوه ویتنام",
        "ویتنام",
        "تیره",
        "روبوستا",
        "کاکائو، ادویه",
        310000,
    ),
    (
        "colombia-ground",
        1,
        "آسیاب کلمبیا",
        "کلمبیا",
        "متوسط",
        "عربیکا",
        "کارامل",
        440000,
    ),
    (
        "brazil-ground",
        1,
        "آسیاب برزیل",
        "برزیل",
        "متوسط",
        "عربیکا",
        "فندق",
        380000,
    ),
    (
        "espresso-classic",
        2,
        "اسپرسو کلاسیک",
        "ترکیبی",
        "تیره",
        "ترکیبی",
        "شکلات تلخ",
        350000,
    ),
    (
        "espresso-crema",
        2,
        "اسپرسو کرما",
        "ترکیبی",
        "متوسط",
        "ترکیبی",
        "کارامل، فندق",
        390000,
    ),
    (
        "espresso-intense",
        2,
        "اسپرسو اینتنس",
        "ترکیبی",
        "تیره",
        "ترکیبی",
        "کاکائو",
        330000,
    ),
    (
        "kenya",
        3,
        "قهوه کنیا",
        "کنیا",
        "روشن",
        "عربیکا",
        "توت، مرکبات",
        560000,
    ),
    (
        "ethiopia-filter",
        3,
        "اتیوپی فیلتری",
        "اتیوپی",
        "روشن",
        "عربیکا",
        "یاس، هلو",
        530000,
    ),
    (
        "guatemala",
        3,
        "قهوه گواتمالا",
        "گواتمالا",
        "متوسط",
        "عربیکا",
        "شکلات، سیب",
        460000,
    ),
]


# ============================================================
# CUSTOMERS
# ============================================================

CUSTOMERS = [
    ("آرمان", "نمونه"),
    ("سارا", "نمونه"),
    ("نیما", "نمونه"),
    ("مریم", "نمونه"),
]


# ============================================================
# ASSETS
# ============================================================

ASSETS = (
    Path(__file__).resolve().parents[2]
    / "demo_assets"
)


# ============================================================
# MANAGEMENT COMMAND
# ============================================================

class Command(BaseCommand):

    help = (
        "Seed a disposable local demo store; "
        "never use on production."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--confirm-demo",
            action="store_true",
        )

    @transaction.atomic
    def handle(self, *args, **options):

        # ----------------------------------------------------
        # ENVIRONMENT VALIDATION
        # ----------------------------------------------------

        if not settings.DEBUG or not options["confirm_demo"]:
            raise CommandError(
                "Requires DEBUG=True and --confirm-demo. "
                "Use a disposable development database only."
            )

        # ----------------------------------------------------
        # VALIDATE WEBP ASSETS
        # ----------------------------------------------------

        for code, *_ in PRODUCTS:
            image_path = ASSETS / f"{code}.webp"

            if not image_path.is_file():
                raise CommandError(
                    f"Missing image: {code}.webp"
                )

        # ----------------------------------------------------
        # CREATE CATEGORIES
        # ----------------------------------------------------

        cats = []

        for slug, name in CATEGORIES:

            cat = Category.objects.filter(
                slug=slug
            ).first()

            if cat is None:

                if Category.objects.filter(
                    name=name
                ).exists():
                    raise CommandError(
                        f"Category name collision: {name}"
                    )

                cat = Category.objects.create(
                    slug=slug,
                    name=name,
                )

            if cat.name != name:
                raise CommandError(
                    f"Category slug collision: {slug}"
                )

            cats.append(cat)

        # ----------------------------------------------------
        # CREATE PRODUCTS AND VARIANTS
        # ----------------------------------------------------

        variants = []

        for (
            code,
            index,
            name,
            origin,
            roast,
            species,
            notes,
            price,
        ) in PRODUCTS:

            product, created = Product.objects.get_or_create(
                slug=f"demo-{code}",
                defaults={
                    "category": cats[index],
                    "name": name,
                    "product_type": Product.ProductType.COFFEE,
                    "description": (
                        f"{name} با رست {roast} "
                        f"و یادداشت طعمی {notes}."
                    ),
                    "origin": origin,
                    "roast_level": roast,
                    "species": species,
                    "tasting_notes": notes,
                    "is_featured": code in {
                        "colombia",
                        "brazil",
                        "espresso-classic",
                    },
                    "is_active": True,
                },
            )

            if (
                product.name != name
                or product.category_id != cats[index].pk
            ):
                raise CommandError(
                    f"Product collision: demo-{code}"
                )

            # ------------------------------------------------
            # PRODUCT IMAGE - WEBP
            # ------------------------------------------------

            if not product.images.filter(
                is_primary=True
            ).exists():

                image = ProductImage(
                    product=product,
                    alt_text=name,
                    is_primary=True,
                )

                image_path = ASSETS / f"{code}.webp"

                image.image.save(
                    f"{code}.webp",
                    ContentFile(image_path.read_bytes()),
                    save=False,
                )

                image.save()

            # ------------------------------------------------
            # PRODUCT VARIANTS
            # ------------------------------------------------

            for grams, multiplier in [
                (250, 1),
                (500, 2),
                (1000, 4),
            ]:

                sku = f"DEMO-{code.upper()}-{grams}"

                variant, new = (
                    ProductVariant.objects.get_or_create(
                        sku=sku,
                        defaults={
                            "product": product,
                            "title": f"{grams} گرم",
                            "weight_grams": grams,
                            "option_label": (
                                "آسیاب‌شده"
                                if index == 1
                                else "دانه"
                            ),
                            "price_rial": (
                                price * 10 * multiplier
                            ),
                            "is_active": True,
                        },
                    )
                )

                if variant.product_id != product.pk:
                    raise CommandError(
                        f"SKU collision: {sku}"
                    )

                # Stock may already be created by a signal.
                stock, stock_new = Stock.objects.get_or_create(
                    variant=variant
                )

                if new or stock_new:
                    adjust_stock(
                        variant=variant,
                        delta=30,
                        reason="Demo initial stock",
                    )

                variants.append(variant)

        # ----------------------------------------------------
        # SHIPPING CONFIGURATION
        # ----------------------------------------------------

        if not ShippingConfiguration.objects.filter(
            is_configured=True
        ).exists():

            ShippingConfiguration.objects.create(
                fee_rial=500000,
                is_configured=True,
            )

        # ----------------------------------------------------
        # DEMO CUSTOMERS
        # ----------------------------------------------------

        for i, (first, last) in enumerate(CUSTOMERS, 1):

            mobile = f"+98900000000{i}"
            email = f"coffee-demo-{i}@example.invalid"

            user = User.objects.filter(
                mobile=mobile
            ).first()

            # Prevent modifying unrelated accounts.
            if user is not None and (
                user.email != email
                or user.is_staff
                or user.is_superuser
            ):
                raise CommandError(
                    f"Demo user collision: {i}"
                )

            # ------------------------------------------------
            # CREATE NEW CUSTOMER WITH PASSWORD
            # ------------------------------------------------

            if user is None:

                user = User.objects.create_user(
                    mobile=mobile,
                    password=DEMO_PASSWORD,
                    email=email,
                    first_name=first,
                    last_name=last,
                    is_phone_verified=True,
                    is_active=True,
                )

                self.stdout.write(
                    self.style.SUCCESS(
                        f"Created demo customer: {mobile}"
                    )
                )

            # ------------------------------------------------
            # ENABLE PASSWORD FOR EXISTING DEMO CUSTOMER
            # ------------------------------------------------

            elif not user.has_usable_password():

                user.set_password(DEMO_PASSWORD)

                user.save(
                    update_fields=["password"]
                )

                self.stdout.write(
                    self.style.SUCCESS(
                        f"Demo password configured: {mobile}"
                    )
                )

            # ------------------------------------------------
            # CUSTOMER ADDRESS
            # ------------------------------------------------

            address, _ = Address.objects.get_or_create(
                user=user,
                is_default=True,
                defaults={
                    "recipient_name": f"{first} {last}",
                    "recipient_mobile": mobile,
                    "province": "تهران",
                    "city": "تهران",
                    "postal_code": "1111111111",
                    "full_address": (
                        "نشانی آزمایشی - خیابان نمونه"
                    ),
                    "building_number": "۱",
                    "unit": "۲",
                },
            )

            # ------------------------------------------------
            # CUSTOMER CART
            # ------------------------------------------------

            cart, _ = Cart.objects.get_or_create(
                user=user
            )

            key = f"demo-order-v1-{i}"

            # ------------------------------------------------
            # DEMO ORDERS
            # ------------------------------------------------

            if (
                i <= 3
                and not Order.objects.filter(
                    user=user,
                    idempotency_key=key,
                ).exists()
            ):

                if cart.items.exists():
                    raise CommandError(
                        f"Demo cart {i} is not empty; "
                        "refusing to overwrite it."
                    )

                variant = variants[(i - 1) * 3]

                CartItem.objects.create(
                    cart=cart,
                    variant=variant,
                    quantity=1,
                    price_at_add_rial=variant.price_rial,
                )

                order = create_order(
                    user=user,
                    address=address,
                    idempotency_key=key,
                )

                # --------------------------------------------
                # SIMULATED PAYMENT
                # --------------------------------------------

                attempt = PaymentAttempt.objects.create(
                    order=order,
                    attempt_number=1,
                    amount_rial=order.total_rial,
                    idempotency_key=f"demo-payment-v1-{i}",
                    gateway_reference=f"DEMO-NOT-REAL-{i}",
                    status=PaymentAttempt.Status.AWAITING,
                    gateway_payload={
                        "demo": True,
                        "no_real_payment": True,
                    },
                )

                apply_verified_result(
                    attempt_id=attempt.pk,
                    event_key=f"demo-event-v1-{i}",
                    reference=attempt.gateway_reference,
                    result="success",
                    payload={
                        "demo": True,
                        "no_real_payment": True,
                    },
                )

                order.refresh_from_db()

                if order.status != Order.Status.PROCESSING:
                    raise CommandError(
                        "Demo payment could not be committed; "
                        "transaction rolled back."
                    )

                # --------------------------------------------
                # SHIPPED ORDER
                # --------------------------------------------

                if i >= 2:

                    Shipment.objects.create(
                        order=order,
                        carrier_name="ارسال آزمایشی",
                        tracking_code=f"DEMO-{i}",
                    )

                    transition_order(
                        order=order,
                        new_status=Order.Status.SHIPPED,
                        reason="Demo shipment",
                    )

                # --------------------------------------------
                # DELIVERED ORDER
                # --------------------------------------------

                if i == 3:

                    transition_order(
                        order=order,
                        new_status=Order.Status.DELIVERED,
                        reason="Demo delivery",
                    )

            # ------------------------------------------------
            # DEMO CART FOR FOURTH CUSTOMER
            # ------------------------------------------------

            if i == 4 and not cart.items.exists():

                variant = variants[0]

                CartItem.objects.create(
                    cart=cart,
                    variant=variant,
                    quantity=2,
                    price_at_add_rial=variant.price_rial,
                )

        # ----------------------------------------------------
        # SUCCESS OUTPUT
        # ----------------------------------------------------

        self.stdout.write(
            self.style.SUCCESS(
                "\nDemo catalog, WebP images, stock, "
                "customers and orders ready."
            )
        )

        self.stdout.write(
            self.style.SUCCESS(
                "\nDemo customer password: "
                f"{DEMO_PASSWORD}"
            )
        )

        self.stdout.write(
            self.style.SUCCESS(
                "\nDemo customers:"
            )
        )

        for i in range(1, 5):
            self.stdout.write(
                f"  +98900000000{i}"
            )