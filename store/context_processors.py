from .services import cart_count


def cart(request):
    """Expose the number of items in the shopper's cart to every template."""
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {"cart_count": 0}
    return {"cart_count": cart_count(user)}
