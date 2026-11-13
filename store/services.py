"""Cart and order rules, kept apart from the HTTP layer."""
from decimal import Decimal
from typing import NamedTuple

from django.db import transaction
from django.db.models import F, Prefetch, Sum

from .models import Cart, CartItem, OrderItem, Product


class CartError(Exception):
    """A cart or checkout problem whose message is safe to show the shopper."""


class CartOutcome(NamedTuple):
    message: str
    level: str = "success"


def get_cart(user):
    return Cart.objects.get_or_create(user=user)[0]


def get_cart_with_items(user):
    items = CartItem.objects.select_related("product")
    return Cart.objects.prefetch_related(Prefetch("items", items)).get_or_create(
        user=user
    )[0]


def cart_count(user):
    total = CartItem.objects.filter(cart__user=user).aggregate(total=Sum("quantity"))
    return total["total"] or 0


@transaction.atomic
def add_item(user, product, quantity):
    if not product.in_stock:
        raise CartError(f"{product.title} is sold out.")

    cart = get_cart(user)
    existing = CartItem.objects.filter(cart=cart, product=product).first()
    current = existing.quantity if existing else 0
    if current >= product.stock:
        raise CartError(
            f"Your cart already holds all {product.stock} available of {product.title}."
        )

    new_quantity = min(current + quantity, product.stock)
    CartItem.objects.update_or_create(
        cart=cart, product=product, defaults={"quantity": new_quantity}
    )
    if new_quantity - current < quantity:
        return CartOutcome(
            f"Only {product.stock} of {product.title} available. "
            f"Your cart now holds {new_quantity}.",
            "warning",
        )
    return CartOutcome(f"Added {product.title} to your cart.")


def set_item_quantity(item, quantity):
    stock = item.product.stock
    if stock == 0:
        raise CartError(f"{item.product.title} is sold out. Remove it to check out.")

    item.quantity = min(quantity, stock)
    item.save(update_fields=["quantity"])
    if item.quantity < quantity:
        return CartOutcome(
            f"Only {stock} of {item.product.title} available.", "warning"
        )
    return CartOutcome("Cart updated.")


@transaction.atomic
def place_order(user, order):
    """Save the unsaved ``order`` from the user's cart, all or nothing.

    Raising inside this function rolls back the order, every stock decrement
    and the cart clear together.
    """
    cart = Cart.objects.select_for_update().filter(user=user).first()
    items = (
        list(cart.items.select_related("product").order_by("product_id")) if cart else []
    )
    if not items:
        raise CartError("Your cart is empty.")

    order.user = user
    order.total_price = sum((item.line_total for item in items), Decimal("0.00"))
    order.save()

    for item in items:
        # The stock check and the decrement are one UPDATE, so two buyers can
        # never both take the last unit.
        claimed = Product.objects.filter(
            pk=item.product_id, stock__gte=item.quantity
        ).update(stock=F("stock") - item.quantity)
        if not claimed:
            raise CartError(
                f"There isn't enough stock left of {item.product.title}. "
                "Please review your cart."
            )

    OrderItem.objects.bulk_create(
        OrderItem(
            order=order,
            product=item.product,
            product_title=item.product.title,
            unit_price=item.product.price,
            quantity=item.quantity,
        )
        for item in items
    )
    cart.items.all().delete()
    return order
