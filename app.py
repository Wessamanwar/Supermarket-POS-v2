import json
import os
from functools import wraps
from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "supermarket-pos-secret-key")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PRODUCTS_FILE = os.path.join(BASE_DIR, "products.json")

USERS = {
    "admin": {"password": "123", "role": "admin", "name": "Store Manager"},
    "cashier": {"password": "123", "role": "cashier", "name": "Cashier Desk 1"},
}

PROMO_CODES = {
    "SAVE10": {"type": "percent", "value": 10, "min_total": 0, "description": "10% off total bill"},
    "WELCOME20": {"type": "percent", "value": 20, "min_total": 50, "description": "20% off orders >= 50"},
    "VIP15": {"type": "fixed", "value": 15, "min_total": 100, "description": "$15 off orders >= 100"},
}

SAMPLE_CART = [
    {"id": 1, "name": "Milk", "price": 25.0, "qty": 2},
    {"id": 2, "name": "Bread", "price": 10.0, "qty": 3},
]


def load_products():
    if not os.path.exists(PRODUCTS_FILE):
        default_products = [
            {"id": 1, "name": "Milk", "price": 25.0, "stock": 20, "category": "Dairy"},
            {"id": 2, "name": "Bread", "price": 10.0, "stock": 35, "category": "Bakery"},
            {"id": 3, "name": "Eggs", "price": 60.0, "stock": 15, "category": "Dairy"},
        ]
        save_products(default_products)
        return default_products

    with open(PRODUCTS_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
        if isinstance(data, list):
            return data
        return data.get("products", [])


def save_products(products):
    with open(PRODUCTS_FILE, "w", encoding="utf-8") as f:
        json.dump(products, f, indent=2, ensure_ascii=False)


def get_product_by_id(products, product_id):
    for item in products:
        if str(item.get("id")) == str(product_id):
            return item
    return None


def get_current_cart():
    if "cart" not in session:
        session["cart"] = [dict(item) for item in SAMPLE_CART]
    return session["cart"]


def calculate_cart_totals(cart, promo_code=None):
    subtotal = round(
        sum(float(item.get("price", 0)) * int(item.get("qty", 0)) for item in cart),
        2,
    )
    discount = 0.0
    valid_code = None

    if promo_code:
        code = str(promo_code).strip().upper()
        if code in PROMO_CODES:
            rule = PROMO_CODES[code]
            if subtotal >= float(rule.get("min_total", 0)):
                valid_code = code
                if rule["type"] == "percent":
                    discount = round(subtotal * (float(rule["value"]) / 100.0), 2)
                elif rule["type"] == "fixed":
                    discount = round(min(float(rule["value"]), subtotal), 2)

    total = round(max(subtotal - discount, 0.0), 2)
    return {
        "subtotal": subtotal,
        "discount": discount,
        "total": total,
        "applied_code": valid_code,
    }


def calculate_change(total_amount, cash_received):
    try:
        total_val = round(float(total_amount), 2)
        cash_val = round(float(cash_received), 2)
    except (TypeError, ValueError):
        return {
            "valid_input": False,
            "sufficient": False,
            "cash_received": None,
            "change": 0.0,
            "shortage": round(float(total_amount), 2) if total_amount else 0.0,
        }

    if cash_val < 0:
        return {
            "valid_input": False,
            "sufficient": False,
            "cash_received": cash_val,
            "change": 0.0,
            "shortage": total_val,
        }

    if cash_val >= total_val:
        return {
            "valid_input": True,
            "sufficient": True,
            "cash_received": cash_val,
            "change": round(cash_val - total_val, 2),
            "shortage": 0.0,
        }

    return {
        "valid_input": True,
        "sufficient": False,
        "cash_received": cash_val,
        "change": 0.0,
        "shortage": round(total_val - cash_val, 2),
    }


def login_required(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if "user" not in session:
            flash("Please log in first.", "warning")
            return redirect(url_for("login"))
        return view_func(*args, **kwargs)

    return wrapped


def role_required(*allowed_roles):
    def decorator(view_func):
        @wraps(view_func)
        def wrapped(*args, **kwargs):
            if "user" not in session:
                flash("Please log in first.", "warning")
                return redirect(url_for("login"))
            user_role = session.get("role")
            if user_role not in allowed_roles:
                flash("Access denied: insufficient permissions.", "danger")
                return redirect(url_for("pos"))
            return view_func(*args, **kwargs)

        return wrapped

    return decorator


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "").strip()
        user = USERS.get(username)
        if user and user["password"] == password:
            session["user"] = username
            session["role"] = user["role"]
            session["name"] = user["name"]
            flash(f"Welcome back, {user['name']}!", "success")
            if user["role"] == "admin":
                return redirect(url_for("dashboard"))
            return redirect(url_for("pos"))
        flash("Invalid username or password.", "danger")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))


@app.route("/")
@login_required
def home():
    if session.get("role") == "admin":
        return redirect(url_for("dashboard"))
    return redirect(url_for("pos"))


@app.route("/dashboard")
@role_required("admin")
def dashboard():
    products = load_products()
    return render_template("dashboard.html", products=products, promo_codes=PROMO_CODES)


@app.route("/pos", methods=["GET", "POST"])
@login_required
def pos():
    products = load_products()
    cart = get_current_cart()
    applied_code = session.get("promo_code")
    cash_raw = session.get("cash_received", "")

    if request.method == "POST":
        action = request.form.get("action", "apply_promo").strip()

        if action == "apply_promo":
            code = request.form.get("promo_code", "").strip().upper()
            current_totals = calculate_cart_totals(cart, None)
            if not code:
                session.pop("promo_code", None)
                applied_code = None
                flash("Promo code cleared.", "info")
            elif code not in PROMO_CODES:
                flash("Invalid promo code.", "danger")
            else:
                rule = PROMO_CODES[code]
                if current_totals["subtotal"] < rule["min_total"]:
                    flash(
                        f"Code {code} requires a minimum subtotal of {rule['min_total']:.2f}.",
                        "warning",
                    )
                else:
                    session["promo_code"] = code
                    applied_code = code
                    flash(f"Promo code {code} applied!", "success")

        elif action == "calculate_change":
            cash_raw = request.form.get("cash_received", "").strip()
            session["cash_received"] = cash_raw
            totals_now = calculate_cart_totals(cart, applied_code)
            calc = calculate_change(totals_now["total"], cash_raw)
            if not calc["valid_input"]:
                flash("Enter a valid non-negative cash amount.", "danger")
            elif not calc["sufficient"]:
                flash(
                    f"Insufficient cash! Short by {calc['shortage']:.2f}.",
                    "warning",
                )
            else:
                flash(f"Change due: {calc['change']:.2f}", "success")

    totals = calculate_cart_totals(cart, applied_code)
    if applied_code and totals["applied_code"] is None:
        session.pop("promo_code", None)
        applied_code = None

    change_info = None
    if cash_raw != "":
        change_info = calculate_change(totals["total"], cash_raw)

    return render_template(
        "pos.html",
        products=products,
        cart=cart,
        subtotal=totals["subtotal"],
        discount=totals["discount"],
        total=totals["total"],
        applied_code=applied_code,
        promo_codes=PROMO_CODES,
        cash_received=cash_raw,
        change_info=change_info,
    )


@app.route("/pos/cart/add", methods=["POST"])
@login_required
def add_to_cart():
    products = load_products()
    cart = get_current_cart()
    product_id = request.form.get("product_id", "").strip()

    try:
        add_qty = int(request.form.get("qty", "1"))
    except ValueError:
        add_qty = 1

    if add_qty <= 0:
        flash("Quantity must be at least 1.", "danger")
        return redirect(url_for("pos"))

    product = get_product_by_id(products, product_id)
    if not product:
        flash("Selected product not found.", "danger")
        return redirect(url_for("pos"))

    stock_limit = int(product.get("stock", 999999))
    existing = next((item for item in cart if str(item["id"]) == str(product["id"])), None)
    current_qty = int(existing["qty"]) if existing else 0

    if current_qty + add_qty > stock_limit:
        flash(
            f"Only {stock_limit} unit(s) of {product['name']} available in stock.",
            "warning",
        )
        return redirect(url_for("pos"))

    if existing:
        existing["qty"] = current_qty + add_qty
    else:
        cart.append(
            {
                "id": product["id"],
                "name": product["name"],
                "price": float(product["price"]),
                "qty": add_qty,
            }
        )

    session["cart"] = cart
    session.modified = True
    flash(f"Added {product['name']} to cart.", "success")
    return redirect(url_for("pos"))


@app.route("/pos/cart/quantity/<product_id>", methods=["POST"])
@login_required
def update_cart_quantity(product_id):
    products = load_products()
    cart = get_current_cart()
    item = next((c for c in cart if str(c["id"]) == str(product_id)), None)

    if not item:
        flash("Item not found in cart.", "warning")
        return redirect(url_for("pos"))

    step = request.form.get("step", "").strip()
    qty_raw = request.form.get("qty", "").strip()

    if step == "inc":
        new_qty = int(item["qty"]) + 1
    elif step == "dec":
        new_qty = int(item["qty"]) - 1
    else:
        try:
            new_qty = int(qty_raw)
        except ValueError:
            flash("Please enter a valid quantity.", "danger")
            return redirect(url_for("pos"))

    if new_qty <= 0:
        cart[:] = [c for c in cart if str(c["id"]) != str(product_id)]
        session["cart"] = cart
        session.modified = True
        flash(f"Removed {item['name']} from cart.", "info")
        return redirect(url_for("pos"))

    product = get_product_by_id(products, product_id)
    if product and "stock" in product:
        stock_limit = int(product["stock"])
        if new_qty > stock_limit:
            flash(
                f"Cannot exceed available stock ({stock_limit}) for {item['name']}.",
                "warning",
            )
            return redirect(url_for("pos"))

    item["qty"] = new_qty
    session["cart"] = cart
    session.modified = True
    flash(f"Updated {item['name']} quantity to {new_qty}.", "success")
    return redirect(url_for("pos"))

#
@app.route("/pos/cart/remove/<product_id>", methods=["POST"])
@login_required
def remove_from_cart(product_id):
    cart = get_current_cart()
    before_len = len(cart)
    cart[:] = [c for c in cart if str(c["id"]) != str(product_id)]
    session["cart"] = cart
    session.modified = True

    if len(cart) < before_len:
        flash("Item removed from cart.", "info")
    else:
        flash("Item was not in cart.", "warning")
    return redirect(url_for("pos"))


if __name__ == "__main__":
    app.run(debug=True)
