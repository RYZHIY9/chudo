from db import DB_PATH, get_connection

SCHEMA = """
CREATE TABLE roles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL
);

CREATE TABLE users (
    login TEXT PRIMARY KEY,
    login_lower TEXT UNIQUE NOT NULL,
    last_name TEXT NOT NULL,
    first_name TEXT NOT NULL,
    middle_name TEXT,
    role_id INTEGER NOT NULL REFERENCES roles(id)
);

CREATE TABLE categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL
);

CREATE TABLE subcategories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category_id INTEGER NOT NULL REFERENCES categories(id),
    name TEXT NOT NULL,
    UNIQUE(category_id, name)
);

CREATE TABLE manufacturers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL
);

CREATE TABLE products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    category_id INTEGER NOT NULL REFERENCES categories(id),
    subcategory_id INTEGER REFERENCES subcategories(id),
    manufacturer_id INTEGER REFERENCES manufacturers(id),
    image_path TEXT,
    composition TEXT,
    description TEXT,
    price REAL NOT NULL CHECK (price >= 0)
);

CREATE TABLE sizes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    value TEXT UNIQUE NOT NULL
);

CREATE TABLE product_sizes (
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    size_id INTEGER NOT NULL REFERENCES sizes(id),
    quantity INTEGER NOT NULL DEFAULT 0 CHECK (quantity >= 0),
    PRIMARY KEY (product_id, size_id)
);

CREATE TABLE orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_date TEXT NOT NULL,
    client_last_name TEXT NOT NULL,
    client_first_name TEXT NOT NULL,
    client_middle_name TEXT,
    created_by_login TEXT REFERENCES users(login)
);

CREATE TABLE order_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    product_id INTEGER NOT NULL REFERENCES products(id),
    size_id INTEGER NOT NULL REFERENCES sizes(id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price REAL NOT NULL CHECK (unit_price >= 0),
    UNIQUE(order_id, product_id, size_id)
);
"""


def seed(conn):
    cur = conn.cursor()

    # ---------- Роли ----------
    cur.executemany(
        "INSERT INTO roles(id, name) VALUES (?, ?)",
        [(1, "admin"), (2, "manager"), (3, "user")],
    )

    # ---------- Пользователи (логин + ФИО + роль) ----------
    users = [
        ("admin",   "admin",   "Иванов",  "Иван",  "Иванович",  1),
        ("manager", "manager", "Петров",  "Пётр",  "Петрович",  2),
        ("user",    "user",    "Сидоров", "Семён", "Семёнович", 3),
    ]
    cur.executemany(
        "INSERT INTO users(login, login_lower, last_name, first_name, "
        "middle_name, role_id) VALUES (?, ?, ?, ?, ?, ?)",
        users,
    )

    # ---------- Категории ----------
    cur.executemany(
        "INSERT INTO categories(id, name) VALUES (?, ?)",
        [(1, "Мужская обувь"), (2, "Женская обувь")],
    )

    # ---------- Подкатегории ----------
    cur.executemany(
        "INSERT INTO subcategories(id, category_id, name) VALUES (?, ?, ?)",
        [
            (1, 1, "Кроссовки"),
            (2, 1, "Ботинки"),
            (3, 1, "Туфли"),
            (4, 2, "Кроссовки"),
            (5, 2, "Ботинки"),
            (6, 2, "Туфли"),
        ],
    )

    # ---------- Производители ----------
    cur.executemany(
        "INSERT INTO manufacturers(id, name) VALUES (?, ?)",
        [(1, "Nike"), (2, "Adidas"), (3, "Ecco"), (4, "Salomon")],
    )

    # ---------- Размеры (id 1..8 = 36..43) ----------
    cur.executemany(
        "INSERT INTO sizes(id, value) VALUES (?, ?)",
        [(i, str(35 + i)) for i in range(1, 9)],
    )

    # ---------- Товары (12 штук) ----------
    # id, name, category_id, subcategory_id, manufacturer_id,
    # image_path, composition, description, price
    products = [
        (1,  "Кроссовки Run Fast",     1, 1, 1, "images/run_fast.jpg",
             "Текстиль, резина",       "Лёгкие беговые кроссовки",           5990.0),
        (2,  "Ботинки Winter Pro",     1, 2, 3, "images/winter_pro.jpg",
             "Кожа, мех",              "Тёплые зимние ботинки",              12490.0),
        (3,  "Кроссовки City Lady",    2, 4, 2, "images/city_lady.jpg",
             "Текстиль",               "Женские городские кроссовки",        4790.0),
        (4,  "Туфли Classic Oxford",   1, 3, 3, "images/classic_oxford.jpg",
             "Натуральная кожа",       "Классические туфли под костюм",      8990.0),
        (5,  "Кроссовки Air Zoom",     1, 1, 1, "images/air_zoom.jpg",
             "Сетка, амортизация",     "Кроссовки для длинных дистанций",    8490.0),
        (6,  "Ботинки Trek Mountain",  1, 2, 4, "images/trek_mountain.jpg",
             "Нубук, мембрана",        "Треккинговые ботинки",               10990.0),
        (7,  "Туфли Elegance",         2, 6, 3, "images/elegance.jpg",
             "Замша",                  "Женские туфли на каблуке",            7490.0),
        (8,  "Кроссовки Sport Lady",   2, 4, 1, "images/sport_lady.jpg",
             "Текстиль, резина",       "Женские кроссовки для фитнеса",       6290.0),
        (9,  "Ботинки Autumn Comfort", 2, 5, 3, "images/autumn_comfort.jpg",
             "Кожа",                   "Демисезонные женские ботинки",        9490.0),
        (10, "Кроссовки Street Style", 1, 1, 2, "images/street_style.jpg",
             "Текстиль",               "Повседневные кроссовки",              5490.0),
        (11, "Туфли Office Lady",      2, 6, 2, "images/office_lady.jpg",
             "Экокожа",                "Женские офисные туфли",               6990.0),
        (12, "Ботинки Winter Lady",    2, 5, 1, "images/winter_lady.jpg",
             "Кожа, мех",              "Женские зимние ботинки",             11490.0),
    ]
    cur.executemany(
        "INSERT INTO products(id, name, category_id, subcategory_id, "
        "manufacturer_id, image_path, composition, description, price) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        products,
    )

    # ---------- Остатки (product_id, size_id, quantity) ----------
    # size_id: 1=36, 2=37, 3=38, 4=39, 5=40, 6=41, 7=42, 8=43
    stock = [
        (1,  5, 5), (1,  6, 3), (1,  7, 0), (1,  8, 2),
        (2,  6, 4), (2,  7, 4), (2,  8, 2),
        (3,  1, 6), (3,  2, 1), (3,  3, 3),
        (4,  5, 2), (4,  6, 4), (4,  7, 1),
        (5,  5, 3), (5,  6, 3), (5,  7, 3), (5,  8, 1),
        (6,  6, 2), (6,  7, 3), (6,  8, 2),
        (7,  1, 4), (7,  2, 3), (7,  3, 0),
        (8,  1, 5), (8,  2, 4), (8,  3, 2),
        (9,  2, 3), (9,  3, 4), (9,  4, 2),
        (10, 5, 6), (10, 6, 5), (10, 7, 4),
        (11, 1, 3), (11, 2, 5), (11, 3, 4),
        (12, 1, 2), (12, 2, 3), (12, 3, 3),
    ]
    cur.executemany(
        "INSERT INTO product_sizes(product_id, size_id, quantity) VALUES (?, ?, ?)",
        stock,
    )


def init_db():
    if DB_PATH.exists():
        print(f"БД уже существует: {DB_PATH}")
        print("Если нужно пересоздать — удали файл и запусти снова.")
        return

    conn = get_connection()
    try:
        conn.executescript(SCHEMA)
        seed(conn)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    print(f"БД создана: {DB_PATH}")


if __name__ == "__main__":
    init_db()