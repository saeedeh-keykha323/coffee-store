from django.test import SimpleTestCase, TestCase

from apps.cart.serializers import CartItemDeleteSerializer


class CartItemDeleteSerializerTests(SimpleTestCase):
    def test_missing_item_id_is_rejected(self):
        serializer = CartItemDeleteSerializer(data={})
        self.assertFalse(serializer.is_valid())

    def test_malformed_item_id_is_rejected(self):
        serializer = CartItemDeleteSerializer(data={"item_id": "not-an-id"})
        self.assertFalse(serializer.is_valid())

    def test_non_positive_item_id_is_rejected(self):
        serializer = CartItemDeleteSerializer(data={"item_id": 0})
        self.assertFalse(serializer.is_valid())


from rest_framework.test import APIRequestFactory, force_authenticate

from apps.accounts.models import User
from apps.cart.models import Cart, CartItem
from apps.cart.views import CartView
from apps.catalog.models import Category, Product, ProductVariant


class CartDeleteApiTests(TestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.user = User.objects.create_user(
            mobile="+989121111111",
            password="StrongPassword!123",
            is_active=True,
            is_phone_verified=True,
        )
        self.other_user = User.objects.create_user(
            mobile="+989121111112",
            password="StrongPassword!123",
            is_active=True,
            is_phone_verified=True,
        )
        category = Category.objects.create(name="Cart Test", slug="cart-test")
        product = Product.objects.create(
            category=category,
            name="Coffee",
            slug="cart-test-coffee",
            product_type=Product.ProductType.COFFEE,
            description="Test coffee",
            is_active=True,
        )
        self.variant = ProductVariant.objects.create(
            product=product,
            sku="CART-TEST-1",
            title="250g",
            price_rial=100000,
            is_active=True,
        )
        self.cart = Cart.objects.create(user=self.user)
        self.other_cart = Cart.objects.create(user=self.other_user)

    def delete(self, user, payload):
        request = self.factory.delete("/api/v1/cart/", payload, format="json")
        force_authenticate(request, user=user)
        return CartView.as_view()(request)

    def test_missing_and_malformed_ids_return_400(self):
        self.assertEqual(self.delete(self.user, {}).status_code, 400)
        self.assertEqual(
            self.delete(self.user, {"item_id": "invalid"}).status_code, 400
        )

    def test_nonexistent_and_other_users_items_return_404(self):
        self.assertEqual(self.delete(self.user, {"item_id": 999999}).status_code, 404)
        other_item = CartItem.objects.create(
            cart=self.other_cart,
            variant=self.variant,
            quantity=1,
            price_at_add_rial=100000,
        )
        self.assertEqual(
            self.delete(self.user, {"item_id": other_item.pk}).status_code, 404
        )
        self.assertTrue(CartItem.objects.filter(pk=other_item.pk).exists())

    def test_valid_delete_succeeds_and_repeated_delete_is_404(self):
        item = CartItem.objects.create(
            cart=self.cart, variant=self.variant, quantity=1, price_at_add_rial=100000
        )
        self.assertEqual(self.delete(self.user, {"item_id": item.pk}).status_code, 200)
        self.assertFalse(CartItem.objects.filter(pk=item.pk).exists())
        self.assertEqual(self.delete(self.user, {"item_id": item.pk}).status_code, 404)
