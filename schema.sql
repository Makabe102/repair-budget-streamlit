CREATE TABLE IF NOT EXISTS rooms (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    budget REAL NOT NULL CHECK (budget > 0)
);

CREATE TABLE IF NOT EXISTS purchases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    room_id INTEGER NOT NULL,
    quantity REAL NOT NULL CHECK (quantity > 0),
    unit TEXT NOT NULL,
    unit_price REAL NOT NULL CHECK (unit_price > 0),
    purchase_date TEXT NOT NULL,
    note TEXT DEFAULT '',
    FOREIGN KEY (room_id) REFERENCES rooms(id) ON DELETE RESTRICT
);
