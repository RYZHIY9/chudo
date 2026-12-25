from functools import wraps
from flask import session, redirect, url_for, flash

ROLE_GUEST = "guest"


def get_current_user():
    """Данные пользователя из session или гость."""
    login = session.get("login")
    if not login:
        return {
            "login": None,
            "role": ROLE_GUEST,
            "last_name": "Гость",
            "first_name": "",
            "middle_name": "",
        }

    from db import get_connection
    conn = get_connection()
    row = conn.execute(
        """
        SELECT u.login, u.last_name, u.first_name, u.middle_name, r.name AS role
        FROM users u
        JOIN roles r ON r.id = u.role_id
        WHERE u.login = ?
        """,
        (login,),
    ).fetchone()
    conn.close()

    if row is None:
        session.clear()
        return {
            "login": None,
            "role": ROLE_GUEST,
            "last_name": "Гость",
            "first_name": "",
            "middle_name": "",
        }
    return dict(row)


def login_user(login_str):
    """
    Вход по логину (без пароля, регистр не важен).
    При успехе кладёт логин в сессию и возвращает True.
    """
    login_str = (login_str or "").strip()
    if not login_str:
        return False

    from db import get_connection
    conn = get_connection()
    row = conn.execute(
        "SELECT login FROM users WHERE login_lower = ?",
        (login_str.lower(),),
    ).fetchone()
    conn.close()

    if row is None:
        return False

    session["login"] = row["login"]
    return True


def register_user(login_str, last_name, first_name, middle_name=""):
    """
    Регистрирует пользователя с ролью 'user' (id=3).
    Возвращает (True, None) при успехе или (False, 'текст ошибки').
    """
    login_str = (login_str or "").strip()
    last_name = (last_name or "").strip()
    first_name = (first_name or "").strip()
    middle_name = (middle_name or "").strip()

    if not login_str:
        return False, "Введите логин"
    if len(login_str) < 3:
        return False, "Логин должен быть не короче 3 символов"
    if " " in login_str:
        return False, "Логин не должен содержать пробелов"
    if not last_name:
        return False, "Введите фамилию"
    if not first_name:
        return False, "Введите имя"

    login_lower = login_str.lower()

    from db import get_connection
    conn = get_connection()
    try:
        exists = conn.execute(
            "SELECT 1 FROM users WHERE login_lower = ?", (login_lower,)
        ).fetchone()
        if exists:
            return False, "Такой логин уже занят"

        conn.execute(
            "INSERT INTO users(login, login_lower, last_name, first_name, "
            "middle_name, role_id) VALUES (?, ?, ?, ?, ?, 3)",
            (login_str, login_lower, last_name, first_name, middle_name),
        )
        conn.commit()
    finally:
        conn.close()

    return True, None


def logout_user():
    session.clear()


def can_place_orders(user):
    """Заказывать может только роль 'user'."""
    return user["role"] == "user"


# ---------- Декораторы ----------

def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get("login"):
            flash("Нужно войти в систему", "warning")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return wrapper


def role_required(*roles):
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            user = get_current_user()
            if user["role"] not in roles:
                flash("Недостаточно прав", "error")
                return redirect(url_for("catalog"))
            return f(*args, **kwargs)
        return wrapper
    return decorator