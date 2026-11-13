from decimal import Decimal

from django.core.management.base import BaseCommand

from store.models import Product


def unsplash(photo_id):
    return f"https://images.unsplash.com/photo-{photo_id}?auto=format&fit=crop&w=800&q=80"


PRODUCTS = [
    {
        "title": "Studio Wireless Headphones",
        "description": (
            "Over-ear headphones with soft memory-foam cushions, deep and balanced "
            "sound, and a battery that lasts a full week of commuting. "
            "Folds flat into the included travel case."
        ),
        "price": Decimal("129.00"),
        "stock": 24,
        "image_url": unsplash("1505740420928-5e560c06d30e"),
    },
    {
        "title": "Minimal Smart Watch",
        "description": (
            "A clean round face on a soft silicone strap. Tracks steps, sleep and "
            "heart rate, shows your notifications, and stays out of the way the "
            "rest of the time."
        ),
        "price": Decimal("189.00"),
        "stock": 12,
        "image_url": unsplash("1523275335684-37898b6baf30"),
    },
    {
        "title": "Instant Film Camera",
        "description": (
            "Point, shoot and hold the print a minute later. A simple two-lens "
            "camera with a built-in flash, made for birthdays, road trips and "
            "fridge doors."
        ),
        "price": Decimal("99.00"),
        "stock": 3,
        "image_url": unsplash("1526170375885-4d8ecf77b99f"),
    },
    {
        "title": "Commuter Backpack",
        "description": (
            "Water-resistant woven shell, a padded sleeve for a 15-inch laptop, and "
            "enough pockets to end the search for your keys. "
            "Carries 20 litres without looking like it."
        ),
        "price": Decimal("74.50"),
        "stock": 30,
        "image_url": unsplash("1553062407-98eeb64c6a62"),
    },
    {
        "title": "Classic Black Sunglasses",
        "description": (
            "A timeless acetate frame with polarized lenses that cut glare and "
            "block 100% of UV. Comes with a hard case and a cleaning cloth."
        ),
        "price": Decimal("58.00"),
        "stock": 40,
        "image_url": unsplash("1572635196237-14b3f281503f"),
    },
    {
        "title": "Trail Runner Sneakers",
        "description": (
            "A breathable knit upper on a cushioned, high-grip sole. "
            "Light enough for a long run and sturdy enough for the gravel path "
            "that comes after it."
        ),
        "price": Decimal("112.00"),
        "stock": 18,
        "image_url": unsplash("1491553895911-0055eca6402d"),
    },
    {
        "title": "Stoneware Mug",
        "description": (
            "A rounded 12 oz mug with a generous handle and a smooth white glaze. "
            "Dishwasher and microwave safe, and pleasantly heavy in the hand."
        ),
        "price": Decimal("18.00"),
        "stock": 60,
        "image_url": unsplash("1514228742587-6b1558fcca3d"),
    },
    {
        "title": "Industrial Floor Lamp",
        "description": (
            "Powder-coated steel with an adjustable shade that throws warm light "
            "exactly where you want it. Takes a standard E26 bulb."
        ),
        "price": Decimal("145.00"),
        "stock": 0,
        "image_url": unsplash("1507473885765-e6ed057f782c"),
    },
]


class Command(BaseCommand):
    help = "Add the sample products. Safe to re-run: existing products are left alone."

    def handle(self, *args, **options):
        created_count = 0
        for data in PRODUCTS:
            fields = {key: value for key, value in data.items() if key != "title"}
            _, created = Product.objects.get_or_create(
                title=data["title"], defaults=fields
            )
            created_count += created

        self.stdout.write(
            self.style.SUCCESS(
                f"Added {created_count} products "
                f"({len(PRODUCTS) - created_count} already existed)."
            )
        )
