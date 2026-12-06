import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "repair_tracker.db"
SCHEMA_PATH = BASE_DIR / "schema.sql"

DEFAULT_ROOMS = [
    ("Кухня", 18000.0),
    ("Вітальня", 22000.0),
    ("Спальня", 14000.0),
    ("Ванна кімната", 16000.0),
    ("Коридор", 9000.0),
]

DEFAULT_PURCHASES = [
    ("Плитка настінна 30x60", "Ванна кімната", 12.0, "м²", 540.0, "2026-11-12", "Світло-сіра матова"),
    ("Клей для плитки Ceresit", "Ванна кімната", 4.0, "міш.", 385.0, "2026-11-13", "Посилена фіксація"),
    ("Ламінат дуб світлий", "Вітальня", 20.0, "м²", 490.0, "2026-11-14", "Клас 32, товщина 8 мм"),
    ("Підкладка під ламінат", "Вітальня", 22.0, "м²", 65.0, "2026-11-14", "Екструдований пінополістирол"),
    ("Фарба латексна біла", "Спальня", 2.0, "відра", 1450.0, "2026-11-15", "Матова мийна, 10 л"),
    ("Шпаклівка фінішна", "Спальня", 3.0, "міш.", 420.0, "2026-11-16", "Для стін і стелі"),
    ("Фартух керамічний", "Кухня", 5.0, "м²", 680.0, "2026-11-17", "Робоча зона"),
    ("Стільниця вологостійка", "Кухня", 1.0, "шт.", 4850.0, "2026-11-18", "Довжина 3 м"),
    ("Шпалери флізелінові", "Коридор", 6.0, "рул.", 590.0, "2026-11-19", "Стійкі до стирання"),
    ("Плінтус підлоговий ПВХ", "Коридор", 8.0, "шт.", 145.0, "2026-11-20", "З кабель-каналом"),
]


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.create_function("u_lower", 1, lambda s: s.lower() if s else "")
    return conn


def init_db():
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with get_connection() as conn:
        conn.executescript(schema_sql)
        cur = conn.execute("SELECT COUNT(*) FROM rooms")
        if cur.fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO rooms (name, budget) VALUES (?, ?)",
                DEFAULT_ROOMS,
            )
        cur = conn.execute("SELECT COUNT(*) FROM purchases")
        if cur.fetchone()[0] == 0:
            room_map = {
                row["name"]: row["id"]
                for row in conn.execute("SELECT id, name FROM rooms")
            }
            rows = [
                (title, room_map[room], qty, unit, price, dt, note)
                for title, room, qty, unit, price, dt, note in DEFAULT_PURCHASES
            ]
            conn.executemany(
                """
                INSERT INTO purchases
                    (title, room_id, quantity, unit, unit_price, purchase_date, note)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )


def list_rooms():
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, name, budget FROM rooms ORDER BY name"
        ).fetchall()
    return [dict(row) for row in rows]


def add_room(name, budget):
    clean = name.strip()
    if not clean:
        raise ValueError("Назва приміщення не може бути порожньою.")
    if budget <= 0:
        raise ValueError("Бюджет має бути більшим за нуль.")
    with get_connection() as conn:
        try:
            conn.execute(
                "INSERT INTO rooms (name, budget) VALUES (?, ?)",
                (clean, float(budget)),
            )
        except sqlite3.IntegrityError:
            raise ValueError("Приміщення з такою назвою вже існує.")


def delete_room(room_id):
    with get_connection() as conn:
        cnt = conn.execute(
            "SELECT COUNT(*) FROM purchases WHERE room_id = ?",
            (int(room_id),),
        ).fetchone()[0]
        if cnt > 0:
            raise ValueError("Не можна видалити приміщення, поки в ньому є закупівлі.")
        conn.execute("DELETE FROM rooms WHERE id = ?", (int(room_id),))


def list_purchases(room_id=None, query=""):
    sql = """
        SELECT
            p.id,
            p.purchase_date,
            p.title,
            r.name AS room_name,
            p.room_id,
            p.quantity,
            p.unit,
            p.unit_price,
            ROUND(p.quantity * p.unit_price, 2) AS total_cost,
            p.note
        FROM purchases p
        JOIN rooms r ON r.id = p.room_id
        WHERE 1 = 1
    """
    params = []
    if room_id is not None:
        sql += " AND p.room_id = ?"
        params.append(int(room_id))
    q = query.strip()
    if q:
        sql += " AND (u_lower(p.title) LIKE ? OR u_lower(p.note) LIKE ?)"
        like = f"%{q.lower()}%"
        params.extend([like, like])
    sql += " ORDER BY p.purchase_date DESC, p.id DESC"
    with get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [dict(row) for row in rows]


def get_room_summary():
    sql = """
        SELECT
            r.id,
            r.name AS room_name,
            r.budget,
            ROUND(COALESCE(SUM(p.quantity * p.unit_price), 0), 2) AS spent
        FROM rooms r
        LEFT JOIN purchases p ON p.room_id = r.id
        GROUP BY r.id, r.name, r.budget
        ORDER BY r.name
    """
    with get_connection() as conn:
        rows = conn.execute(sql).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item["remaining"] = round(item["budget"] - item["spent"], 2)
        result.append(item)
    return result


def add_purchase(title, room_id, quantity, unit, unit_price, purchase_date, note=""):
    clean_title = title.strip()
    clean_unit = unit.strip()
    if not clean_title:
        raise ValueError("Вкажіть назву матеріалу або роботи.")
    if quantity <= 0 or unit_price <= 0:
        raise ValueError("Кількість і ціна мають бути більшими за нуль.")
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO purchases
                (title, room_id, quantity, unit, unit_price, purchase_date, note)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                clean_title,
                int(room_id),
                float(quantity),
                clean_unit or "шт.",
                float(unit_price),
                str(purchase_date),
                note.strip(),
            ),
        )


def update_purchase(purchase_id, title, room_id, quantity, unit, unit_price, purchase_date, note=""):
    clean_title = title.strip()
    if not clean_title:
        raise ValueError("Назва не може бути порожньою.")
    if quantity <= 0 or unit_price <= 0:
        raise ValueError("Кількість і ціна мають бути більшими за нуль.")
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE purchases
            SET title = ?, room_id = ?, quantity = ?, unit = ?,
                unit_price = ?, purchase_date = ?, note = ?
            WHERE id = ?
            """,
            (
                clean_title,
                int(room_id),
                float(quantity),
                unit.strip() or "шт.",
                float(unit_price),
                str(purchase_date),
                note.strip(),
                int(purchase_id),
            ),
        )


def delete_purchase(purchase_id):
    with get_connection() as conn:
        conn.execute("DELETE FROM purchases WHERE id = ?", (int(purchase_id),))
