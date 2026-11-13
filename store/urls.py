from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

urlpatterns = [
    # Catalog
    path("", views.product_list, name="product_list"),
    path("products", views.product_list, name="products"),
    path("products/<int:pk>", views.product_detail, name="product_detail"),
    # Accounts
    path("register", views.register, name="register"),
    path(
        "login",
        auth_views.LoginView.as_view(
            template_name="accounts/login.html", redirect_authenticated_user=True
        ),
        name="login",
    ),
    path("logout", views.logout_view, name="logout"),
    # Cart
    path("cart", views.cart_detail, name="cart"),
    path("cart/add/<int:product_id>", views.add_to_cart, name="cart_add"),
    path("cart/items/<int:item_id>/update", views.update_cart_item, name="cart_update"),
    path("cart/items/<int:item_id>/remove", views.remove_cart_item, name="cart_remove"),
    # Checkout and orders
    path("checkout", views.checkout, name="checkout"),
    path("orders", views.order_list, name="order_list"),
    path("orders/<int:pk>", views.order_detail, name="order_detail"),
]
