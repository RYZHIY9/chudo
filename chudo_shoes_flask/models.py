from datetime import date
from db import get_connection

# ---------- Каталог ----------

def get_categories():
    conn = get_connection()
    rows = conn.execute("SELECT id, name FROM categories ORDER BY name").fetchall()
    conn.close()
    return rows

def get_products(search="", category_id=None, sort="name"):
    sql = """
        SELECT p.id, p.name, p.image_path, p.price, p.description,
               c.name AS category, m.name AS manufacturer
        FROM products p
        JOIN categories c ON c.id = p.category_id
        LEFT JOIN manufacturers m ON m.id = p.manufacturer_id
        WHERE EXISTS (
            SELECT 1 FROM product_sizes ps
            WHERE ps.product_id = p.id AND ps.quantity > 0
        )
    """
    params = []

    if search:
        sql += " AND p.name LIKE ?"
        params.append(f"%{search}%")

    if category_id:
        sql += " AND p.category_id = ?"
        params.append(category_id)

    if sort == "price_asc":
        sql += " ORDER BY p.price ASC"
    elif sort == "price_desc":
        sql += " ORDER BY p.price DESC"
    else:
        sql += " ORDER BY p.name ASC"

    conn = get_connection()
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return rows

def get_product(product_id):
    conn = get_connection()
    row = conn.execute("SELECT * FROM products WHERE id = ?",
                       (product_id,)).fetchone()
    conn.close()
    return row

def get_sizes_for_product(product_id):
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT s.id, s.value, ps.quantity
        FROM product_sizes ps
        JOIN sizes s ON s.id = ps.size_id
        WHERE ps.product_id = ? AND ps.quantity > 0
        ORDER BY CAST(s.value AS INTEGER)
        """,
        (product_id,),
    ).fetchall()
    conn.close()
    return rows

# ---------- Заказы ----------

def create_order(login, last_name, first_name, middle_name, items):
    """items: [{"product_id": int, "size_id": int, "quantity": int}, ...]"""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO orders(order_date, client_last_name, client_first_name, "
            "client_middle_name, created_by_login) VALUES (?, ?, ?, ?, ?)",
            (date.today().isoformat(), last_name, first_name, middle_name, login),
        )
        order_id = cur.lastrowid

        for it in items:
            price_row = cur.execute(
                "SELECT price FROM products WHERE id = ?", (it["product_id"],)
            ).fetchone()
            if price_row is None:
                raise ValueError("Товар не найден")

            cur.execute(
                "UPDATE product_sizes SET quantity = quantity - ? "
                "WHERE product_id = ? AND size_id = ? AND quantity >= ?",
                (it["quantity"], it["product_id"], it["size_id"], it["quantity"]),
            )
            if cur.rowcount == 0:
                raise ValueError("Недостаточно товара на складе")

            cur.execute(
                "INSERT INTO order_items(order_id, product_id, size_id, "
                "quantity, unit_price) VALUES (?, ?, ?, ?, ?)",
                (order_id, it["product_id"], it["size_id"],
                 it["quantity"], price_row["price"]),
            )

        conn.commit()
        return order_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def list_orders(search=""):
    sql = """
        SELECT o.id, o.order_date, o.client_last_name, o.client_first_name,
               o.client_middle_name,
               COALESCE(SUM(oi.quantity * oi.unit_price), 0) AS total
        FROM orders o
        LEFT JOIN order_items oi ON oi.order_id = o.id
        WHERE 1=1
    """
    params = []
    if search:
        like = f"%{search}%"
        sql += (" AND (o.client_last_name LIKE ? OR o.client_first_name LIKE ? "
                "OR o.client_middle_name LIKE ?)")
        params += [like, like, like]

    sql += " GROUP BY o.id ORDER BY o.order_date DESC, o.id DESC"

    conn = get_connection()
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return rows

def get_order(order_id):
    conn = get_connection()
    row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    conn.close()
    return row

def get_order_items(order_id):
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT oi.id, p.name AS product, s.value AS size,
               oi.quantity, oi.unit_price,
               oi.quantity * oi.unit_price AS line_total
        FROM order_items oi
        JOIN products p ON p.id = oi.product_id
        JOIN sizes s ON s.id = oi.size_id
        WHERE oi.order_id = ?
        ORDER BY oi.id
        """,
        (order_id,),
    ).fetchall()
    conn.close()
    return rows

def delete_order(order_id):
    conn = get_connection()
    try:
        for it in conn.execute(
            "SELECT product_id, size_id, quantity FROM order_items WHERE order_id = ?",
            (order_id,),
        ).fetchall():
            conn.execute(
                "UPDATE product_sizes SET quantity = quantity + ? "
                "WHERE product_id = ? AND size_id = ?",
                (it["quantity"], it["product_id"], it["size_id"]),
            )
        conn.execute("DELETE FROM orders WHERE id = ?", (order_id,))
        conn.commit()
    finally:
        conn.close()

def update_order_client(order_id, last_name, first_name, middle_name):
    conn = get_connection()
    conn.execute(
        "UPDATE orders SET client_last_name = ?, client_first_name = ?, "
        "client_middle_name = ? WHERE id = ?",
        (last_name, first_name, middle_name, order_id),
    )
    conn.commit()
    conn.close()

def list_users(search=""):
    """Все пользователи с ролью. Поиск по ФИО. Только для админа."""
    sql = """
        SELECT u.login, u.last_name, u.first_name, u.middle_name,
               r.name AS role
        FROM users u
        JOIN roles r ON r.id = u.role_id
        WHERE 1=1
    """
    params = []
    if search:
        like = f"%{search}%"
        sql += (" AND (u.last_name LIKE ? OR u.first_name LIKE ? "
                "OR u.middle_name LIKE ? OR u.login LIKE ?)")
        params += [like, like, like, like]

    sql += " ORDER BY u.last_name, u.first_name"

    conn = get_connection()
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return rows