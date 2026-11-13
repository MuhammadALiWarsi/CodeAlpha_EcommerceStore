# Carryall: a Django e-commerce store

A small full-stack store with a product catalog, user accounts, a database-backed shopping cart, checkout with stock control, order history and an admin panel.

**Stack:** Python 3.12+, Django 6.1, SQLite, server-rendered HTML templates, Tailwind CSS (via CDN) and vanilla JavaScript.

## Getting started

Run these commands from the project folder.

### 1. Create a virtual environment and install dependencies

Windows (PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

If PowerShell refuses to run the activation script, run `Set-ExecutionPolicy -Scope Process RemoteSigned` and try again.

### 2. Set up the database

```bash
python manage.py migrate
```

### 3. Add the sample products

```bash
python manage.py seed_products
```

This adds 8 products, including one with low stock and one that is sold out. It is safe to run again: products that already exist are left alone.

### 4. Create an admin user

```bash
python manage.py createsuperuser
```

Follow the prompts. This account can log in to the store as well as the admin panel.

### 5. Start the server

```bash
python manage.py runserver
```

| Page | URL |
| --- | --- |
| Store | <http://127.0.0.1:8000/> |
| Admin panel | <http://127.0.0.1:8000/admin> |

To get a regular test shopper, click **Register** in the store and create an account.

An internet connection is needed for Tailwind, the web fonts and the Unsplash product photos.

## Trying it out

1. Register an account at `/register`.
2. Add products to the cart from the home page or a product page.
3. At `/cart`, change quantities and watch the subtotal update without a page reload.
4. Check out at `/checkout`. Placing the order creates it, reduces stock and empties the cart.
5. See the order at `/orders`.
6. In `/admin`, change the order's status and refresh `/orders` to see it update.

## Routes

| URL | Purpose | Login required |
| --- | --- | --- |
| `/`, `/products` | Product grid | No |
| `/products/<id>` | Product details and quantity selector | No |
| `/register`, `/login`, `/logout` | Accounts | No |
| `/cart` | View and edit the cart | Yes |
| `/checkout` | Shipping form and order placement | Yes |
| `/orders` | Order history with item breakdowns | Yes |
| `/orders/<id>` | Single order and confirmation page | Yes |
| `/admin` | Manage products, orders and users | Staff |

Cart changes go to `POST /cart/add/<product_id>`, `POST /cart/items/<id>/update` and `POST /cart/items/<id>/remove`. The JavaScript calls them and gets JSON back. With JavaScript off, the same forms work with normal page reloads.

## Project structure

```text
config/                 Project settings and root URLs
store/
  models.py             Product, Cart, CartItem, Order, OrderItem
  services.py           Cart rules and order placement
  views.py              Request handling
  forms.py              Registration, quantity and checkout forms
  admin.py              Admin panel configuration
  urls.py               Store routes
  tests.py              Test suite
  management/commands/
    seed_products.py    Sample data
templates/              HTML templates (accounts/ and store/)
static/                 CSS, JavaScript and the placeholder image
```

## How orders work

Everything in `services.place_order` runs in one database transaction:

- The order total is calculated on the server from current product prices.
- Each stock reduction is a single conditional `UPDATE`, so two shoppers can't both buy the last unit.
- If any item is short on stock, the order, the stock changes and the cart clear are all rolled back.
- Each order line keeps its own copy of the product title and price, so later catalog changes don't alter order history.

## Running the tests

```bash
python manage.py test
```

## Before deploying

This project is set up for local development. There is no payment processing, so orders are recorded without taking money. To put it online:

- Set `DJANGO_DEBUG=0`, `DJANGO_SECRET_KEY` to a long random value, and `DJANGO_ALLOWED_HOSTS` to your space-separated domain names.
- Serve static files properly, for example with `collectstatic` and WhiteNoise. Django doesn't serve them when debug is off.
- Replace the Tailwind CDN script with a compiled build.
- Consider PostgreSQL if you expect many concurrent shoppers.
