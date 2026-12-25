from flask import (Flask, render_template, request, redirect,
                   url_for, session, flash)
from init_db import init_db
import models
from auth import (get_current_user, login_user, register_user,
                  logout_user, login_required, role_required,
                  can_place_orders)

app = Flask(__name__)
app.secret_key = "chudo-shoes-secret-key"   # обязательно для сессий

init_db()   # создаст БД при первом запуске


# ---------- Общий контекст для всех шаблонов ----------

@app.context_processor
def inject_user():
    """Во все шаблоны автоматически прокидываем user и can_place_orders."""
    user = get_current_user()
    return {
        "user": user,
        "can_place_orders": can_place_orders(user),
    }


# ---------- Вход / регистрация / выход ----------

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        entered = request.form.get("login", "").strip()
        if login_user(entered):
            flash("Добро пожаловать!", "success")
            return redirect(url_for("catalog"))
        flash("Логин не найден", "error")
    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        ok, err = register_user(
            request.form.get("login", ""),
            request.form.get("last_name", ""),
            request.form.get("first_name", ""),
            request.form.get("middle_name", ""),
        )
        if not ok:
            flash(err, "error")
            return render_template("register.html")

        # после регистрации сразу логиним
        login_user(request.form.get("login", "").strip())
        flash("Регистрация успешна. Добро пожаловать!", "success")
        return redirect(url_for("catalog"))

    return render_template("register.html")


@app.route("/logout")
def logout():
    logout_user()
    flash("Вы вышли из системы", "info")
    return redirect(url_for("catalog"))


# ---------- Каталог ----------

@app.route("/")
@app.route("/catalog")
def catalog():
    user = get_current_user()
    is_guest = user["role"] == "guest"

    # фильтры доступны всем, кроме гостя
    search = request.args.get("search", "") if not is_guest else ""
    sort = request.args.get("sort", "name") if not is_guest else "name"
    category_id = (request.args.get("category_id", type=int)
                   if not is_guest else None)

    products = models.get_products(search, category_id, sort)
    categories = models.get_categories()

    # для каждой модели подтянем доступные размеры
    sizes_by_product = {}
    for p in products:
        sizes_by_product[p["id"]] = models.get_sizes_for_product(p["id"])

    return render_template(
        "catalog.html",
        products=products,
        categories=categories,
        sizes_by_product=sizes_by_product,
        search=search,
        sort=sort,
        category_id=category_id,
    )


@app.route("/product/<int:product_id>")
def product_detail(product_id):
    """Страница товара с фото, описанием и доступными размерами."""
    product = models.get_product_full(product_id)
    if product is None:
        flash("Товар не найден", "error")
        return redirect(url_for("catalog"))

    sizes = models.get_sizes_for_product(product_id)
    return render_template("product.html", product=product, sizes=sizes)


# ---------- Корзина (только роль user) ----------

def _get_cart():
    return session.setdefault("cart", [])


@app.route("/cart")
@role_required("user")
def cart():
    items = _get_cart()
    total = sum(it["quantity"] * it["price"] for it in items)
    return render_template("cart.html", items=items, total=total)


@app.route("/cart/add", methods=["POST"])
@role_required("user")
def cart_add():
    product_id = int(request.form["product_id"])
    size_id = int(request.form["size_id"])
    quantity = int(request.form.get("quantity", 1))

    if quantity <= 0:
        flash("Количество должно быть положительным", "error")
        return redirect(request.referrer or url_for("catalog"))

    product = models.get_product(product_id)
    if product is None:
        flash("Товар не найден", "error")
        return redirect(url_for("catalog"))

    sizes = {s["id"]: s for s in models.get_sizes_for_product(product_id)}
    if size_id not in sizes:
        flash("Такого размера нет в наличии", "error")
        return redirect(request.referrer or url_for("catalog"))

    if quantity > sizes[size_id]["quantity"]:
        flash(f"На складе только {sizes[size_id]['quantity']} шт", "error")
        return redirect(request.referrer or url_for("catalog"))

    cart = _get_cart()
    for it in cart:
        if it["product_id"] == product_id and it["size_id"] == size_id:
            it["quantity"] += quantity
            break
    else:
        cart.append({
            "product_id": product_id,
            "size_id": size_id,
            "quantity": quantity,
            "name": product["name"],
            "size_value": sizes[size_id]["value"],
            "price": product["price"],
            "image_path": product["image_path"] if "image_path" in product.keys() else None,
        })

    session["cart"] = cart
    session.modified = True
    flash("Добавлено в корзину", "success")
    return redirect(request.referrer or url_for("catalog"))


@app.route("/cart/remove", methods=["POST"])
@role_required("user")
def cart_remove():
    idx = int(request.form["index"])
    cart = _get_cart()
    if 0 <= idx < len(cart):
        del cart[idx]
    session["cart"] = cart
    session.modified = True
    return redirect(url_for("cart"))


@app.route("/cart/update", methods=["POST"])
@role_required("user")
def cart_update():
    idx = int(request.form["index"])
    qty = int(request.form["quantity"])
    cart = _get_cart()
    if 0 <= idx < len(cart) and qty > 0:
        # проверяем, что на складе хватает
        sizes = {s["id"]: s for s in models.get_sizes_for_product(cart[idx]["product_id"])}
        size_id = cart[idx]["size_id"]
        if size_id in sizes and qty <= sizes[size_id]["quantity"]:
            cart[idx]["quantity"] = qty
        else:
            flash("Недостаточно товара на складе", "error")
    session["cart"] = cart
    session.modified = True
    return redirect(url_for("cart"))


@app.route("/cart/checkout", methods=["POST"])
@role_required("user")
def cart_checkout():
    cart = _get_cart()
    if not cart:
        flash("Корзина пуста", "warning")
        return redirect(url_for("cart"))

    last = request.form.get("last_name", "").strip()
    first = request.form.get("first_name", "").strip()
    middle = request.form.get("middle_name", "").strip()

    if not last or not first:
        flash("Введите фамилию и имя", "error")
        return redirect(url_for("cart"))

    user = get_current_user()
    try:
        order_id = models.create_order(
            login=user["login"],
            last_name=last,
            first_name=first,
            middle_name=middle,
            items=[{"product_id": it["product_id"],
                    "size_id": it["size_id"],
                    "quantity": it["quantity"]} for it in cart],
        )
    except Exception as e:
        flash(f"Ошибка оформления: {e}", "error")
        return redirect(url_for("cart"))

    session["cart"] = []
    session.modified = True
    flash(f"Заказ №{order_id} оформлен", "success")

    # после оформления роли user доступ к /orders закрыт, поэтому редиректим в каталог
    return redirect(url_for("catalog"))


# ---------- Заказы (только manager и admin) ----------

@app.route("/orders")
@role_required("manager", "admin")
def orders_list():
    search = request.args.get("search", "")
    orders = models.list_orders(search)
    return render_template("orders.html", orders=orders, search=search)


@app.route("/orders/<int:order_id>")
@role_required("manager", "admin")
def order_detail(order_id):
    order = models.get_order(order_id)
    if order is None:
        flash("Заказ не найден", "error")
        return redirect(url_for("orders_list"))

    items = models.get_order_items(order_id)
    total = sum(it["line_total"] for it in items)
    return render_template("order_detail.html", order=order,
                           items=items, total=total)


@app.route("/orders/<int:order_id>/delete", methods=["POST"])
@role_required("manager", "admin")
def order_delete(order_id):
    models.delete_order(order_id)
    flash(f"Заказ №{order_id} удалён", "success")
    return redirect(url_for("orders_list"))


@app.route("/orders/<int:order_id>/edit", methods=["GET", "POST"])
@role_required("admin")   # редактирование — только админ
def order_edit(order_id):
    order = models.get_order(order_id)
    if order is None:
        flash("Заказ не найден", "error")
        return redirect(url_for("orders_list"))

    if request.method == "POST":
        models.update_order_client(
            order_id,
            request.form["last_name"].strip(),
            request.form["first_name"].strip(),
            request.form.get("middle_name", "").strip(),
        )
        flash("Заказ обновлён", "success")
        return redirect(url_for("order_detail", order_id=order_id))

    return render_template("order_edit.html", order=order)

# ---------- Пользователи (только админ) ----------

@app.route("/users")
@role_required("admin")
def users_list():
    search = request.args.get("search", "")
    users = models.list_users(search)
    return render_template("users.html", users=users, search=search)


# ---------- Запуск ----------

if __name__ == "__main__":
    app.run(debug=True)