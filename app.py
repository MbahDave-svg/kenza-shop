import os
import sqlite3
from datetime import datetime
from flask import Flask, render_template, request, jsonify, redirect, url_for, session, g

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "kenza_shop_secret_key")

DATABASE = "kenza_shop.db"


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(error):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()

    db.execute("""
        CREATE TABLE IF NOT EXISTS admins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL
        )
    """)

    db.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            price REAL NOT NULL,
            stock INTEGER NOT NULL,
            image TEXT,
            description TEXT
        )
    """)

    db.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_name TEXT NOT NULL,
            phone TEXT NOT NULL,
            address TEXT NOT NULL,
            total REAL NOT NULL,
            date TEXT NOT NULL
        )
    """)

    db.execute("""
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            price REAL NOT NULL,
            quantity INTEGER NOT NULL,
            subtotal REAL NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders(id),
            FOREIGN KEY (product_id) REFERENCES products(id)
        )
    """)

    admin = db.execute("SELECT * FROM admins WHERE username = ?", ("admin",)).fetchone()
    if not admin:
        db.execute(
            "INSERT INTO admins (username, password) VALUES (?, ?)",
            ("admin", "admin123")
        )

    db.commit()


@app.before_request
def setup():
    init_db()


def get_stock_status(stock):
    if stock == 0:
        return "Out of Stock"
    elif stock <= 5:
        return "Low Stock"
    else:
        return "In Stock"


@app.route("/")
def home():
    db = get_db()
    rows = db.execute("SELECT * FROM products ORDER BY id DESC").fetchall()

    products = []
    categories = set()

    for product in rows:
        categories.add(product["category"])
        products.append({
            "id": product["id"],
            "name": product["name"],
            "category": product["category"],
            "price": product["price"],
            "stock": product["stock"],
            "image": product["image"] if product["image"] else "https://via.placeholder.com/250x300?text=Kenza+Shop",
            "description": product["description"] if product["description"] else "",
            "status": get_stock_status(product["stock"])
        })

    return render_template("home.html", products=products, categories=sorted(categories))


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/contact")
def contact():
    return render_template("contact.html")


@app.route("/cart")
def cart():
    return render_template("cart.html")


@app.route("/get_products", methods=["GET"])
def get_products():
    db = get_db()
    rows = db.execute("SELECT * FROM products ORDER BY id DESC").fetchall()

    products = []
    for product in rows:
        products.append({
            "id": product["id"],
            "name": product["name"],
            "category": product["category"],
            "price": product["price"],
            "stock": product["stock"],
            "image": product["image"] if product["image"] else "https://via.placeholder.com/250x300?text=Kenza+Shop",
            "description": product["description"] if product["description"] else "",
            "status": get_stock_status(product["stock"])
        })

    return jsonify(products)


@app.route("/checkout", methods=["POST"])
def checkout():
    try:
        data = request.get_json()

        customer_name = data.get("customer_name", "").strip()
        phone = data.get("phone", "").strip()
        address = data.get("address", "").strip()
        cart_items = data.get("items", [])

        if not customer_name or not phone or not address:
            return jsonify({"success": False, "message": "All customer fields are required"}), 400

        if not cart_items:
            return jsonify({"success": False, "message": "Cart is empty"}), 400

        db = get_db()
        order_items = []
        total = 0

        for item in cart_items:
            product_id = item.get("product_id")
            quantity = int(item.get("quantity", 0))

            product = db.execute(
                "SELECT * FROM products WHERE id = ?",
                (product_id,)
            ).fetchone()

            if not product:
                return jsonify({"success": False, "message": "A product was not found"}), 404

            if quantity <= 0:
                return jsonify({"success": False, "message": "Invalid quantity"}), 400

            if product["stock"] < quantity:
                return jsonify({
                    "success": False,
                    "message": f"Not enough stock for {product['name']}"
                }), 400

            subtotal = product["price"] * quantity
            total += subtotal

            order_items.append({
                "product_id": product["id"],
                "name": product["name"],
                "price": product["price"],
                "quantity": quantity,
                "subtotal": subtotal
            })

        cursor = db.execute(
            "INSERT INTO orders (customer_name, phone, address, total, date) VALUES (?, ?, ?, ?, ?)",
            (customer_name, phone, address, total, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        )
        order_id = cursor.lastrowid

        for item in order_items:
            db.execute(
                """
                INSERT INTO order_items (order_id, product_id, name, price, quantity, subtotal)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    order_id,
                    item["product_id"],
                    item["name"],
                    item["price"],
                    item["quantity"],
                    item["subtotal"]
                )
            )

            db.execute(
                "UPDATE products SET stock = stock - ? WHERE id = ?",
                (item["quantity"], item["product_id"])
            )

        db.commit()

        return jsonify({
            "success": True,
            "message": "Order placed successfully",
            "total": total
        })

    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


@app.route("/admin")
def admin_login():
    return render_template("admin_login.html")


@app.route("/admin/login", methods=["POST"])
def admin_login_post():
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "").strip()

    db = get_db()
    admin = db.execute(
        "SELECT * FROM admins WHERE username = ? AND password = ?",
        (username, password)
    ).fetchone()

    if admin:
        session["admin"] = True
        return redirect(url_for("admin_dashboard"))

    return render_template("admin_login.html", error="Invalid username or password")


@app.route("/admin/dashboard")
def admin_dashboard():
    if not session.get("admin"):
        return redirect(url_for("admin_login"))

    db = get_db()

    product_rows = db.execute("SELECT * FROM products ORDER BY id DESC").fetchall()
    products = []
    for product in product_rows:
        products.append({
            "id": product["id"],
            "name": product["name"],
            "category": product["category"],
            "price": product["price"],
            "stock": product["stock"],
            "image": product["image"] if product["image"] else "",
            "description": product["description"] if product["description"] else "",
            "status": get_stock_status(product["stock"])
        })

    order_rows = db.execute("SELECT * FROM orders ORDER BY id DESC").fetchall()
    orders = []
    for order in order_rows:
        orders.append({
            "customer_name": order["customer_name"],
            "phone": order["phone"],
            "address": order["address"],
            "total": order["total"],
            "date": order["date"]
        })

    return render_template("admin_dashboard.html", products=products, orders=orders)


@app.route("/admin/add_product", methods=["POST"])
def add_product():
    if not session.get("admin"):
        return redirect(url_for("admin_login"))

    name = request.form.get("name", "").strip()
    category = request.form.get("category", "").strip()
    price = request.form.get("price")
    stock = request.form.get("stock")
    image = request.form.get("image", "").strip()
    description = request.form.get("description", "").strip()

    if not name or not category or not price or not stock:
        return redirect(url_for("admin_dashboard"))

    db = get_db()
    db.execute(
        """
        INSERT INTO products (name, category, price, stock, image, description)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            name,
            category,
            float(price),
            int(stock),
            image if image else "",
            description
        )
    )
    db.commit()

    return redirect(url_for("admin_dashboard"))


@app.route("/admin/edit_product/<int:product_id>")
def edit_product(product_id):
    if not session.get("admin"):
        return redirect(url_for("admin_login"))

    db = get_db()
    product = db.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()

    if not product:
        return redirect(url_for("admin_dashboard"))

    product_data = {
        "id": product["id"],
        "name": product["name"],
        "category": product["category"],
        "price": product["price"],
        "stock": product["stock"],
        "image": product["image"] if product["image"] else "",
        "description": product["description"] if product["description"] else ""
    }

    return render_template("edit_product.html", product=product_data)


@app.route("/admin/update_product/<int:product_id>", methods=["POST"])
def update_product(product_id):
    if not session.get("admin"):
        return redirect(url_for("admin_login"))

    name = request.form.get("name", "").strip()
    category = request.form.get("category", "").strip()
    price = request.form.get("price")
    stock = request.form.get("stock")
    image = request.form.get("image", "").strip()
    description = request.form.get("description", "").strip()

    db = get_db()
    db.execute(
        """
        UPDATE products
        SET name = ?, category = ?, price = ?, stock = ?, image = ?, description = ?
        WHERE id = ?
        """,
        (
            name,
            category,
            float(price),
            int(stock),
            image if image else "",
            description,
            product_id
        )
    )
    db.commit()

    return redirect(url_for("admin_dashboard"))


@app.route("/admin/update_stock/<int:product_id>", methods=["POST"])
def update_stock(product_id):
    if not session.get("admin"):
        return redirect(url_for("admin_login"))

    stock = request.form.get("stock", 0)

    db = get_db()
    db.execute(
        "UPDATE products SET stock = ? WHERE id = ?",
        (int(stock), product_id)
    )
    db.commit()

    return redirect(url_for("admin_dashboard"))


@app.route("/admin/delete_product/<int:product_id>")
def delete_product(product_id):
    if not session.get("admin"):
        return redirect(url_for("admin_login"))

    db = get_db()
    db.execute("DELETE FROM products WHERE id = ?", (product_id,))
    db.commit()

    return redirect(url_for("admin_dashboard"))


@app.route("/admin/logout")
def admin_logout():
    session.pop("admin", None)
    return redirect(url_for("home"))


if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)