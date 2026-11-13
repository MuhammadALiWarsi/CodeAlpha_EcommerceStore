from decimal import Decimal
from io import StringIO

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .models import Cart, CartItem, Order, Product

AJAX = {"HTTP_X_REQUESTED_WITH": "XMLHttpRequest"}
PASSWORD = "s3cure-Passw0rd!"
SHIPPING = {
    "full_name": "Sam Rivera",
    "phone": "",
    "address_line1": "12 Harbor Road",
    "address_line2": "",
    "city": "Portland",
    "state": "OR",
    "postal_code": "97201",
    "country": "USA",
}


class StoreTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("sam", "sam@example.com", PASSWORD)
        cls.other = User.objects.create_user("alex", "alex@example.com", PASSWORD)
        cls.mug = Product.objects.create(
            title="Mug", description="A mug", price=Decimal("10.50"), stock=5
        )
        cls.lamp = Product.objects.create(
            title="Lamp", description="A lamp", price=Decimal("100.00"), stock=2
        )
        cls.sold_out = Product.objects.create(
            title="Chair", description="A chair", price=Decimal("50.00"), stock=0
        )

    def fill_cart(self, user, product, quantity):
        cart, _ = Cart.objects.get_or_create(user=user)
        return CartItem.objects.create(cart=cart, product=product, quantity=quantity)


class AuthTests(StoreTestCase):
    def test_register_creates_account_and_logs_in(self):
        response = self.client.post(
            reverse("register"),
            {
                "username": "newbie",
                "email": "new@example.com",
                "password1": PASSWORD,
                "password2": PASSWORD,
            },
        )
        self.assertRedirects(response, reverse("product_list"))
        user = User.objects.get(username="newbie")
        self.assertEqual(user.email, "new@example.com")
        self.assertNotEqual(user.password, PASSWORD)
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)

    def test_register_requires_email(self):
        response = self.client.post(
            reverse("register"),
            {"username": "x", "email": "", "password1": PASSWORD, "password2": PASSWORD},
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="x").exists())

    def test_protected_pages_redirect_to_login(self):
        for name in ("cart", "checkout", "order_list"):
            url = reverse(name)
            self.assertRedirects(
                self.client.get(url), f"{reverse('login')}?next={url}"
            )

    def test_logout_only_on_post(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("logout")).status_code, 200)
        self.assertIn("_auth_user_id", self.client.session)
        self.client.post(reverse("logout"))
        self.assertNotIn("_auth_user_id", self.client.session)


class CatalogTests(StoreTestCase):
    def test_list_and_detail_are_public(self):
        for url in ("/", "/products"):
            self.assertContains(self.client.get(url), "Mug")
        self.assertContains(self.client.get(f"/products/{self.mug.pk}"), "A mug")

    def test_unknown_product_404s(self):
        self.assertEqual(self.client.get("/products/9999").status_code, 404)

    def test_seed_is_idempotent(self):
        call_command("seed_products", stdout=StringIO())
        first = Product.objects.count()
        call_command("seed_products", stdout=StringIO())
        self.assertEqual(Product.objects.count(), first)
        self.assertGreaterEqual(first, 5)


class CartTests(StoreTestCase):
    def setUp(self):
        self.client.force_login(self.user)

    def add(self, product, quantity=1, **extra):
        return self.client.post(
            reverse("cart_add", args=[product.pk]), {"quantity": quantity}, **extra
        )

    def test_anonymous_add_returns_to_product_after_login(self):
        self.client.logout()
        url = reverse("product_detail", args=[self.mug.pk])
        self.assertRedirects(self.add(self.mug), f"{reverse('login')}?next={url}")

    def test_anonymous_ajax_add_gets_login_url(self):
        self.client.logout()
        response = self.add(self.mug, **AJAX)
        self.assertEqual(response.status_code, 401)
        self.assertIn("/login?next=", response.json()["login_url"])

    def test_adding_twice_merges_into_one_line(self):
        self.add(self.mug, 2)
        self.add(self.mug, 1)
        self.assertEqual(CartItem.objects.get(cart__user=self.user).quantity, 3)

    def test_add_is_capped_at_stock(self):
        response = self.add(self.lamp, 99, **AJAX)
        self.assertEqual(response.json()["level"], "warning")
        self.assertEqual(CartItem.objects.get(cart__user=self.user).quantity, 2)

    def test_sold_out_product_is_rejected(self):
        response = self.add(self.sold_out, **AJAX)
        self.assertEqual(response.status_code, 400)
        self.assertFalse(CartItem.objects.exists())

    def test_invalid_quantities_are_rejected(self):
        for bad in ("0", "-3", "abc", "", "9" * 5000):
            self.assertEqual(self.add(self.mug, bad, **AJAX).status_code, 400, bad)
        self.assertFalse(CartItem.objects.exists())

    def test_update_returns_live_totals(self):
        self.fill_cart(self.user, self.lamp, 1)
        item = self.fill_cart(self.user, self.mug, 1)
        response = self.client.post(
            reverse("cart_update", args=[item.pk]), {"quantity": 3}, **AJAX
        )
        data = response.json()
        self.assertEqual(data["item"]["line_total"], "$31.50")
        self.assertEqual(data["subtotal"], "$131.50")
        self.assertEqual(data["cart_count"], 4)

    def test_update_is_capped_at_stock(self):
        item = self.fill_cart(self.user, self.lamp, 1)
        self.client.post(reverse("cart_update", args=[item.pk]), {"quantity": 50})
        item.refresh_from_db()
        self.assertEqual(item.quantity, 2)

    def test_remove(self):
        item = self.fill_cart(self.user, self.mug, 1)
        self.client.post(reverse("cart_remove", args=[item.pk]))
        self.assertFalse(CartItem.objects.filter(pk=item.pk).exists())

    def test_cannot_touch_another_users_cart(self):
        item = self.fill_cart(self.other, self.mug, 1)
        update = reverse("cart_update", args=[item.pk])
        remove = reverse("cart_remove", args=[item.pk])
        self.assertEqual(self.client.post(update, {"quantity": 2}).status_code, 404)
        self.assertEqual(self.client.post(remove).status_code, 404)
        item.refresh_from_db()
        self.assertEqual(item.quantity, 1)

    def test_mutations_reject_get(self):
        item = self.fill_cart(self.user, self.mug, 1)
        self.assertEqual(
            self.client.get(reverse("cart_remove", args=[item.pk])).status_code, 405
        )

    def test_cart_persists_across_sessions(self):
        self.add(self.mug, 2)
        self.client.logout()
        self.client.force_login(self.user)
        self.assertContains(self.client.get(reverse("cart")), "Mug")


class CheckoutTests(StoreTestCase):
    def setUp(self):
        self.client.force_login(self.user)

    def test_order_decrements_stock_clears_cart_and_records_items(self):
        self.fill_cart(self.user, self.mug, 2)
        self.fill_cart(self.user, self.lamp, 1)

        response = self.client.post(reverse("checkout"), SHIPPING)

        order = Order.objects.get()
        self.assertRedirects(response, f"/orders/{order.pk}?placed=1")
        self.assertEqual(order.user, self.user)
        self.assertEqual(order.total_price, Decimal("121.00"))
        self.assertEqual(order.status, Order.Status.PENDING)
        self.assertEqual(order.city, "Portland")
        self.assertEqual(order.items.count(), 2)
        self.mug.refresh_from_db()
        self.lamp.refresh_from_db()
        self.assertEqual((self.mug.stock, self.lamp.stock), (3, 1))
        self.assertFalse(CartItem.objects.filter(cart__user=self.user).exists())

    def test_invalid_shipping_changes_nothing(self):
        self.fill_cart(self.user, self.mug, 1)
        response = self.client.post(reverse("checkout"), {**SHIPPING, "city": "  "})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Order.objects.exists())
        self.mug.refresh_from_db()
        self.assertEqual(self.mug.stock, 5)

    def test_stock_shortfall_blocks_checkout(self):
        self.fill_cart(self.user, self.mug, 1)
        self.fill_cart(self.user, self.lamp, 2)
        Product.objects.filter(pk=self.lamp.pk).update(stock=1)

        response = self.client.post(reverse("checkout"), SHIPPING)

        self.assertRedirects(response, reverse("cart"))
        self.assertFalse(Order.objects.exists())
        self.mug.refresh_from_db()
        self.assertEqual(self.mug.stock, 5)

    def test_stock_race_rolls_back_the_whole_order(self):
        # Stock vanishes after the view's check but inside place_order.
        from . import services

        self.fill_cart(self.user, self.mug, 1)
        self.fill_cart(self.user, self.lamp, 2)
        Product.objects.filter(pk=self.lamp.pk).update(stock=1)
        order = Order(**SHIPPING)

        with self.assertRaises(services.CartError):
            services.place_order(self.user, order)

        self.assertFalse(Order.objects.exists())
        self.mug.refresh_from_db()
        self.assertEqual(self.mug.stock, 5)
        self.assertEqual(CartItem.objects.filter(cart__user=self.user).count(), 2)

    def test_empty_cart_cannot_check_out(self):
        self.assertRedirects(
            self.client.post(reverse("checkout"), SHIPPING), reverse("cart")
        )
        self.assertFalse(Order.objects.exists())

    def test_resubmitting_does_not_create_a_second_order(self):
        self.fill_cart(self.user, self.mug, 1)
        self.client.post(reverse("checkout"), SHIPPING)
        self.client.post(reverse("checkout"), SHIPPING)
        self.assertEqual(Order.objects.count(), 1)

    def test_history_keeps_price_after_catalog_changes(self):
        self.fill_cart(self.user, self.mug, 1)
        self.client.post(reverse("checkout"), SHIPPING)
        Product.objects.filter(pk=self.mug.pk).update(price=Decimal("99.00"))
        self.mug.delete()
        response = self.client.get(reverse("order_list"))
        self.assertContains(response, "Mug")
        self.assertContains(response, "$10.50")

    def test_orders_are_private(self):
        self.fill_cart(self.other, self.mug, 1)
        self.client.force_login(self.other)
        self.client.post(reverse("checkout"), SHIPPING)
        order = Order.objects.get()

        self.client.force_login(self.user)
        self.assertEqual(self.client.get(f"/orders/{order.pk}").status_code, 404)
        self.assertNotContains(
            self.client.get(reverse("order_list")), f"Order #{order.pk}"
        )
