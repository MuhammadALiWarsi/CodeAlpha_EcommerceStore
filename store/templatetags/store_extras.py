from django import template

register = template.Library()


@register.filter
def money(value):
    """Format an amount for display; also used for the cart's JSON responses."""
    return f"${value:,.2f}"
