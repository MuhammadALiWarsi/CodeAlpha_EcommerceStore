from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import redirect_to_login
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from . import services
from .forms import CheckoutForm, QuantityForm, RegisterForm
from .models import CartItem, Order, Product
from .templatetags.store_extras import money


# --- Accounts ---------------------------------------------------------------


def register(request):
    if request.user.is_authenticated:
        return redirect("product_list")

    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, f"Welcome, {user.username}! Your account is ready.")
        return redirect("product_list")
    return render(request, "accounts/register.html", {"form": form})


def logout_view(request):
    # Logging out changes state, so it needs a CSRF-protected POST.
    # A plain visit to /logout shows a confirmation page instead.
    if request.method == "POST":
        logout(request)
        messages.info(request, "You've been logged out.")
        return redirect("product_list")
    return render(request, "accounts/logout.html")


# --- Catalog ----------------------------------------------------------------


def product_list(request):
    return render(
        request, "store/product_list.html", {"products": Product.objects.all()}
    )


def product_detail(request, pk):
    product = get_object_or_404(Product, pk=pk)
    return render(request, "store/product_detail.html", {"product": product})


# --- Cart -------------------------------------------------------------------


def _is_ajax(request):
    return request.headers.get("x-requested-with") == "XMLHttpRequest"


def _login_response(request, next_url):
    """Send anonymous shoppers to log in, then back to a page they can view.

    ``next_url`` can't be the POST-only URL they just hit: returning there
    after login would be a GET, which those views reject.
    """
    if _is_ajax(request):
        query = urlencode({"next": next_url})
        return JsonResponse(
            {"login_url": f"{reverse('login')}?{query}"}, status=401
        )
    return redirect_to_login(next_url)


def _cart_response(request, message, *, level="success", ok=True, item=None, redirect_to="cart"):
    if not _is_ajax(request):
        getattr(messages, level)(request, message)
        return redirect(redirect_to)

    cart = services.get_cart_with_items(request.user)
    payload = {
        "message": message,
        "level": level,
        "subtotal": money(cart.subtotal),
        "cart_count": cart.item_count,
        "can_checkout": cart.can_checkout,
    }
    if item is not None:
        payload["item"] = {
            "quantity": item.quantity,
            "line_total": money(item.line_total),
            "over_stock": item.over_stock,
        }
    return JsonResponse(payload, status=200 if ok else 400)


def _user_cart_item(request, item_id):
    # Scoping by owner makes another shopper's item a plain 404.
    return get_object_or_404(
        CartItem.objects.select_related("product"),
        pk=item_id,
        cart__user=request.user,
    )


@login_required
def cart_detail(request):
    return render(
        request, "store/cart.html", {"cart": services.get_cart_with_items(request.user)}
    )


@require_POST
def add_to_cart(request, product_id):
    product_url = reverse("product_detail", args=[product_id])
    if not request.user.is_authenticated:
        return _login_response(request, product_url)

    product = get_object_or_404(Product, pk=product_id)
    form = QuantityForm(request.POST)
    if not form.is_valid():
        return _cart_response(
            request, "Enter a quantity of 1 or more.",
            level="error", ok=False, redirect_to=product_url,
        )
    try:
        outcome = services.add_item(
            request.user, product, form.cleaned_data["quantity"]
        )
    except services.CartError as exc:
        return _cart_response(
            request, str(exc), level="error", ok=False, redirect_to=product_url
        )
    return _cart_response(request, outcome.message, level=outcome.level)


@require_POST
def update_cart_item(request, item_id):
    if not request.user.is_authenticated:
        return _login_response(request, reverse("cart"))

    item = _user_cart_item(request, item_id)
    form = QuantityForm(request.POST)
    if not form.is_valid():
        return _cart_response(
            request, "Enter a quantity of 1 or more.", level="error", ok=False, item=item
        )
    try:
        outcome = services.set_item_quantity(item, form.cleaned_data["quantity"])
    except services.CartError as exc:
        return _cart_response(request, str(exc), level="error", ok=False, item=item)
    return _cart_response(request, outcome.message, level=outcome.level, item=item)


@require_POST
def remove_cart_item(request, item_id):
    if not request.user.is_authenticated:
        return _login_response(request, reverse("cart"))

    item = _user_cart_item(request, item_id)
    title = item.product.title
    item.delete()
    return _cart_response(request, f"Removed {title} from your cart.")


# --- Checkout and orders ----------------------------------------------------


@login_required
def checkout(request):
    cart = services.get_cart_with_items(request.user)
    if not cart.items.all():
        messages.info(request, "Your cart is empty. Add something first.")
        return redirect("cart")
    if not cart.can_checkout:
        messages.error(request, "Some items are no longer available in that quantity.")
        return redirect("cart")

    if request.method == "POST":
        form = CheckoutForm(request.POST)
        if form.is_valid():
            try:
                order = services.place_order(
                    request.user, form.save(commit=False)
                )
            except services.CartError as exc:
                messages.error(request, str(exc))
                return redirect("cart")
            return redirect(f"{order.get_absolute_url()}?placed=1")
    else:
        form = CheckoutForm(initial={"full_name": request.user.get_full_name()})

    return render(request, "store/checkout.html", {"cart": cart, "form": form})


def _user_orders(user):
    return Order.objects.filter(user=user).prefetch_related("items")


@login_required
def order_list(request):
    return render(
        request, "store/order_list.html", {"orders": _user_orders(request.user)}
    )


@login_required
def order_detail(request, pk):
    order = get_object_or_404(_user_orders(request.user), pk=pk)
    return render(
        request,
        "store/order_detail.html",
        {"order": order, "just_placed": "placed" in request.GET},
    )
