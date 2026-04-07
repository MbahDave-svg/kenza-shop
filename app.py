import os
from flask import Flask, render_template, request, jsonify, redirect, url_for, session
from pymongo import MongoClient
from bson.objectid import ObjectId
from datetime import datetime

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "kenza_shop_secret_key")

# MongoDB connection
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
client = MongoClient(MONGO_URI)
db = client["kenza_shop"]

products_collection = db["products"]
orders_collection = db["orders"]


def get_stock_status(stock):
    if stock == 0:
        return "Out of Stock"
    elif stock <= 5:
        return "Low Stock"
    else:
        return "In Stock"


@app.route("/")
def home():
    products = []
    categories = set()

    for product in products_collection.find():
        category = product.get("category", "")
        categories.add(category)

        products.append({
            "id": str(product["_id"]),
            "name": product.get("name", ""),
            "category": category,
            "price": product.get("price", 0),
            "stock": product.get("stock", 0),
            "image": product.get("image", "https://via.placeholder.com/250x300?text=Kenza+Shop"),
            "description": product.get("description", ""),
            "status": get_stock_status(product.get("stock", 0))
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
    products = []
    for product in products_collection.find():
        products.append({
            "id": str(product["_id"]),
            "name": product.get("name", ""),
            "category": product.get("category", ""),
            "price": product.get("price", 0),
            "stock": product.get("stock", 0),
            "image": product.get("image", "https://via.placeholder.com/250x300?text=Kenza+Shop"),
            "description": product.get("description", ""),
            "status": get_stock_status(product.get("stock", 0))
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

        order_items = []
        total = 0

        for item in cart_items:
            product_id = item.get("product_id")
            quantity = int(item.get("quantity", 0))

            product = products_collection.find_one({"_id": ObjectId(product_id)})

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
                "product_id": str(product["_id"]),
                "name": product["name"],
                "price": product["price"],
                "quantity": quantity,
                "subtotal": subtotal
            })

        for item in order_items:
            products_collection.update_one(
                {"_id": ObjectId(item["product_id"])},
                {"$inc": {"stock": -item["quantity"]}}
            )

        order = {
            "customer_name": customer_name,
            "phone": phone,
            "address": address,
            "items": order_items,
            "total": total,
            "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }

        orders_collection.insert_one(order)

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
    username = request.form.get("username")
    password = request.form.get("password")

    if username == "admin" and password == "admin123":
        session["admin"] = True
        return redirect(url_for("admin_dashboard"))

    return render_template("admin_login.html", error="Invalid username or password")


@app.route("/admin/dashboard")
def admin_dashboard():
    if not session.get("admin"):
        return redirect(url_for("admin_login"))

    products = []
    for product in products_collection.find():
        products.append({
            "id": str(product["_id"]),
            "name": product.get("name", ""),
            "category": product.get("category", ""),
            "price": product.get("price", 0),
            "stock": product.get("stock", 0),
            "image": product.get("image", ""),
            "description": product.get("description", ""),
            "status": get_stock_status(product.get("stock", 0))
        })

    orders = []
    for order in orders_collection.find().sort("_id", -1):
        orders.append({
            "customer_name": order.get("customer_name", ""),
            "phone": order.get("phone", ""),
            "address": order.get("address", ""),
            "total": order.get("total", 0),
            "date": order.get("date", "")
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

    product = {
        "name": name,
        "category": category,
        "price": float(price),
        "stock": int(stock),
        "image": image if image else "https://via.placeholder.com/250x300?text=Kenza+Shop",
        "description": description
    }

    products_collection.insert_one(product)
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/edit_product/<product_id>")
def edit_product(product_id):
    if not session.get("admin"):
        return redirect(url_for("admin_login"))

    product = products_collection.find_one({"_id": ObjectId(product_id)})
    if not product:
        return redirect(url_for("admin_dashboard"))

    product_data = {
        "id": str(product["_id"]),
        "name": product.get("name", ""),
        "category": product.get("category", ""),
        "price": product.get("price", 0),
        "stock": product.get("stock", 0),
        "image": product.get("image", ""),
        "description": product.get("description", "")
    }

    return render_template("edit_product.html", product=product_data)


@app.route("/admin/update_product/<product_id>", methods=["POST"])
def update_product(product_id):
    if not session.get("admin"):
        return redirect(url_for("admin_login"))

    name = request.form.get("name", "").strip()
    category = request.form.get("category", "").strip()
    price = request.form.get("price")
    stock = request.form.get("stock")
    image = request.form.get("image", "").strip()
    description = request.form.get("description", "").strip()

    products_collection.update_one(
        {"_id": ObjectId(product_id)},
        {
            "$set": {
                "name": name,
                "category": category,
                "price": float(price),
                "stock": int(stock),
                "image": image if image else "https://via.placeholder.com/250x300?text=Kenza+Shop",
                "description": description
            }
        }
    )

    return redirect(url_for("admin_dashboard"))


@app.route("/admin/update_stock/<product_id>", methods=["POST"])
def update_stock(product_id):
    if not session.get("admin"):
        return redirect(url_for("admin_login"))

    stock = request.form.get("stock", 0)

    products_collection.update_one(
        {"_id": ObjectId(product_id)},
        {"$set": {"stock": int(stock)}}
    )

    return redirect(url_for("admin_dashboard"))


@app.route("/admin/delete_product/<product_id>")
def delete_product(product_id):
    if not session.get("admin"):
        return redirect(url_for("admin_login"))

    products_collection.delete_one({"_id": ObjectId(product_id)})
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/logout")
def admin_logout():
    session.pop("admin", None)
    return redirect(url_for("home"))


if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)