from __future__ import annotations

import sqlite3
from pathlib import Path


DEFAULT_DB_PATH = Path(__file__).with_name("stock_tracker.sqlite3")


def connect(db_path: str | Path = DEFAULT_DB_PATH) -> sqlite3.Connection:
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database(connection: sqlite3.Connection) -> None:
    connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            unit TEXT NOT NULL DEFAULT 'Adet',
            critical_stock INTEGER NOT NULL DEFAULT 0 CHECK (critical_stock >= 0),
            description TEXT NOT NULL DEFAULT '',
            current_stock INTEGER NOT NULL DEFAULT 0 CHECK (current_stock >= 0),
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
        );

        CREATE TABLE IF NOT EXISTS stock_movements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL,
            movement_type TEXT NOT NULL CHECK (movement_type IN ('IN', 'OUT')),
            quantity INTEGER NOT NULL CHECK (quantity > 0),
            previous_stock INTEGER NOT NULL CHECK (previous_stock >= 0),
            new_stock INTEGER NOT NULL CHECK (new_stock >= 0),
            note TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE RESTRICT
        );

        CREATE INDEX IF NOT EXISTS idx_products_code ON products(code);
        CREATE INDEX IF NOT EXISTS idx_products_name ON products(name);
        CREATE INDEX IF NOT EXISTS idx_movements_product_id ON stock_movements(product_id);
        CREATE INDEX IF NOT EXISTS idx_movements_created_at ON stock_movements(created_at);
        """
    )
    _migrate_products_columns(connection)
    connection.commit()


def _migrate_products_columns(connection: sqlite3.Connection) -> None:
    columns = {row[1] for row in connection.execute("PRAGMA table_info(products)").fetchall()}
    if "unit" not in columns:
        connection.execute(
            "ALTER TABLE products ADD COLUMN unit TEXT NOT NULL DEFAULT 'adet'"
        )
    connection.execute(
        """
        UPDATE products
        SET unit = lower(trim(unit))
        WHERE unit != lower(trim(unit))
        """
    )
    if "critical_stock" not in columns:
        connection.execute(
            "ALTER TABLE products ADD COLUMN critical_stock INTEGER NOT NULL DEFAULT 0"
        )
    if "description" not in columns:
        connection.execute(
            "ALTER TABLE products ADD COLUMN description TEXT NOT NULL DEFAULT ''"
        )
