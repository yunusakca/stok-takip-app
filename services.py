from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from models import Product, StockMovement


class StockTrackerError(Exception):
    """Base exception for user-facing stock tracker errors."""


class ValidationError(StockTrackerError):
    pass


class DuplicateProductCodeError(StockTrackerError):
    pass


class ProductNotFoundError(StockTrackerError):
    pass


class InsufficientStockError(StockTrackerError):
    pass


class ExcelImportError(StockTrackerError):
    pass


def _normalize_code(code: str) -> str:
    if code is None:
        return ""
    return str(code).strip().upper()


def _normalize_name(name: str) -> str:
    if name is None:
        return ""
    return " ".join(str(name).strip().split())


def _normalize_unit(unit: str) -> str:
    if unit is None:
        return ""
    return " ".join(str(unit).strip().split()).lower()


def _normalize_description(description: Any) -> str:
    if description is None:
        return ""
    return str(description).strip()


def _parse_non_negative_int(value: Any, field_name: str, row_number: int | None = None) -> int:
    if value is None or value == "":
        return 0
    try:
        number = int(value)
    except (TypeError, ValueError) as exc:
        location = f" Satir: {row_number}." if row_number is not None else ""
        raise ValidationError(f"{field_name} tam sayi olmalidir.{location}") from exc
    if isinstance(value, float) and not value.is_integer():
        location = f" Satir: {row_number}." if row_number is not None else ""
        raise ValidationError(f"{field_name} tam sayi olmalidir.{location}")
    if isinstance(value, str) and value.strip() != str(number):
        location = f" Satir: {row_number}." if row_number is not None else ""
        raise ValidationError(f"{field_name} tam sayi olmalidir.{location}")
    if number < 0:
        location = f" Satir: {row_number}." if row_number is not None else ""
        raise ValidationError(f"{field_name} negatif olamaz.{location}")
    return number


def _product_from_row(row: sqlite3.Row) -> Product:
    return Product(
        id=row["id"],
        code=row["code"],
        name=row["name"],
        unit=row["unit"],
        critical_stock=row["critical_stock"],
        description=row["description"],
        current_stock=row["current_stock"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _movement_from_row(row: sqlite3.Row) -> StockMovement:
    return StockMovement(
        id=row["id"],
        product_id=row["product_id"],
        product_code=row["product_code"],
        product_name=row["product_name"],
        movement_type=row["movement_type"],
        quantity=row["quantity"],
        previous_stock=row["previous_stock"],
        new_stock=row["new_stock"],
        note=row["note"],
        created_at=row["created_at"],
    )


def create_product(
    connection: sqlite3.Connection,
    code: str,
    name: str,
    unit: str = "Adet",
    critical_stock: int = 0,
    description: str = "",
) -> Product:
    normalized_code = _normalize_code(code)
    normalized_name = _normalize_name(name)
    normalized_unit = _normalize_unit(unit)
    parsed_critical_stock = _parse_non_negative_int(critical_stock, "Kritik stok")
    normalized_description = _normalize_description(description)

    if not normalized_code:
        raise ValidationError("Urun kodu bos olamaz.")
    if not normalized_name:
        raise ValidationError("Urun adi bos olamaz.")
    if not normalized_unit:
        raise ValidationError("Birim bos olamaz.")

    try:
        cursor = connection.execute(
            """
            INSERT INTO products (code, name, unit, critical_stock, description)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                normalized_code,
                normalized_name,
                normalized_unit,
                parsed_critical_stock,
                normalized_description,
            ),
        )
        connection.commit()
    except sqlite3.IntegrityError as exc:
        if "UNIQUE" in str(exc).upper():
            raise DuplicateProductCodeError("Bu urun kodu zaten kayitli.") from exc
        raise

    return get_product_by_id(connection, cursor.lastrowid)


def update_product(
    connection: sqlite3.Connection,
    product_id: int,
    code: str,
    name: str,
    unit: str,
    critical_stock: int,
    description: str,
) -> Product:
    normalized_code = _normalize_code(code)
    normalized_name = _normalize_name(name)
    normalized_unit = _normalize_unit(unit)
    parsed_critical_stock = _parse_non_negative_int(critical_stock, "Kritik stok")
    normalized_description = _normalize_description(description)

    if not normalized_code:
        raise ValidationError("Urun kodu bos olamaz.")
    if not normalized_name:
        raise ValidationError("Urun adi bos olamaz.")
    if not normalized_unit:
        raise ValidationError("Birim bos olamaz.")

    try:
        cursor = connection.execute(
            """
            UPDATE products
            SET
                code = ?,
                name = ?,
                unit = ?,
                critical_stock = ?,
                description = ?,
                updated_at = datetime('now', 'localtime')
            WHERE id = ?
            """,
            (
                normalized_code,
                normalized_name,
                normalized_unit,
                parsed_critical_stock,
                normalized_description,
                product_id,
            ),
        )
        connection.commit()
    except sqlite3.IntegrityError as exc:
        if "UNIQUE" in str(exc).upper():
            raise DuplicateProductCodeError("Bu urun kodu zaten kayitli.") from exc
        raise

    if cursor.rowcount == 0:
        raise ProductNotFoundError("Urun bulunamadi.")
    return get_product_by_id(connection, product_id)


def list_products(connection: sqlite3.Connection, search: str = "") -> list[Product]:
    normalized_search = search.strip()
    if normalized_search:
        pattern = f"%{normalized_search}%"
        rows = connection.execute(
            """
            SELECT id, code, name, unit, critical_stock, description, current_stock, created_at, updated_at
            FROM products
            WHERE code LIKE ? OR name LIKE ? OR description LIKE ?
            ORDER BY code COLLATE NOCASE
            """,
            (pattern, pattern, pattern),
        ).fetchall()
    else:
        rows = connection.execute(
            """
            SELECT id, code, name, unit, critical_stock, description, current_stock, created_at, updated_at
            FROM products
            ORDER BY code COLLATE NOCASE
            """
        ).fetchall()
    return [_product_from_row(row) for row in rows]


def get_product_by_id(connection: sqlite3.Connection, product_id: int) -> Product:
    row = connection.execute(
        """
        SELECT id, code, name, unit, critical_stock, description, current_stock, created_at, updated_at
        FROM products
        WHERE id = ?
        """,
        (product_id,),
    ).fetchone()
    if row is None:
        raise ProductNotFoundError("Urun bulunamadi.")
    return _product_from_row(row)


def get_product_by_code(connection: sqlite3.Connection, code: str) -> Product:
    row = connection.execute(
        """
        SELECT id, code, name, unit, critical_stock, description, current_stock, created_at, updated_at
        FROM products
        WHERE code = ?
        """,
        (_normalize_code(code),),
    ).fetchone()
    if row is None:
        raise ProductNotFoundError("Urun bulunamadi.")
    return _product_from_row(row)


def adjust_stock(
    connection: sqlite3.Connection,
    product_id: int,
    movement_type: str,
    quantity: int,
    note: str = "",
) -> StockMovement:
    movement_type = movement_type.strip().upper()
    if movement_type not in {"IN", "OUT"}:
        raise ValidationError("Islem tipi IN veya OUT olmalidir.")
    if quantity <= 0:
        raise ValidationError("Miktar sifirdan buyuk olmalidir.")

    note = note.strip()

    with connection:
        row = connection.execute(
            """
            SELECT id, current_stock
            FROM products
            WHERE id = ?
            """,
            (product_id,),
        ).fetchone()
        if row is None:
            raise ProductNotFoundError("Urun bulunamadi.")

        previous_stock = row["current_stock"]
        if movement_type == "IN":
            new_stock = previous_stock + quantity
        else:
            if quantity > previous_stock:
                raise InsufficientStockError("Yetersiz stok nedeniyle cikis yapilamadi.")
            new_stock = previous_stock - quantity

        connection.execute(
            """
            UPDATE products
            SET current_stock = ?, updated_at = datetime('now', 'localtime')
            WHERE id = ?
            """,
            (new_stock, product_id),
        )
        cursor = connection.execute(
            """
            INSERT INTO stock_movements (
                product_id, movement_type, quantity, previous_stock, new_stock, note
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (product_id, movement_type, quantity, previous_stock, new_stock, note),
        )
        movement_id = cursor.lastrowid

    return get_movement_by_id(connection, movement_id)


def get_movement_by_id(connection: sqlite3.Connection, movement_id: int) -> StockMovement:
    row = connection.execute(
        """
        SELECT
            sm.id,
            sm.product_id,
            p.code AS product_code,
            p.name AS product_name,
            sm.movement_type,
            sm.quantity,
            sm.previous_stock,
            sm.new_stock,
            sm.note,
            sm.created_at
        FROM stock_movements sm
        JOIN products p ON p.id = sm.product_id
        WHERE sm.id = ?
        """,
        (movement_id,),
    ).fetchone()
    if row is None:
        raise ValidationError("Hareket kaydi bulunamadi.")
    return _movement_from_row(row)


def list_recent_movements(
    connection: sqlite3.Connection,
    limit: int = 100,
    product_id: int | None = None,
) -> list[StockMovement]:
    if product_id is None:
        rows = connection.execute(
            """
            SELECT
                sm.id,
                sm.product_id,
                p.code AS product_code,
                p.name AS product_name,
                sm.movement_type,
                sm.quantity,
                sm.previous_stock,
                sm.new_stock,
                sm.note,
                sm.created_at
            FROM stock_movements sm
            JOIN products p ON p.id = sm.product_id
            ORDER BY sm.created_at DESC, sm.id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    else:
        rows = connection.execute(
            """
            SELECT
                sm.id,
                sm.product_id,
                p.code AS product_code,
                p.name AS product_name,
                sm.movement_type,
                sm.quantity,
                sm.previous_stock,
                sm.new_stock,
                sm.note,
                sm.created_at
            FROM stock_movements sm
            JOIN products p ON p.id = sm.product_id
            WHERE sm.product_id = ?
            ORDER BY sm.created_at DESC, sm.id DESC
            LIMIT ?
            """,
            (product_id, limit),
        ).fetchall()
    return [_movement_from_row(row) for row in rows]


def import_products_from_excel(connection: sqlite3.Connection, file_path: str | Path) -> int:
    try:
        from openpyxl import load_workbook
    except ImportError as exc:
        raise ExcelImportError(
            "Excel yukleme icin openpyxl kurulu olmalidir. Komut: pip install openpyxl"
        ) from exc

    workbook = load_workbook(file_path, read_only=True, data_only=True)
    sheet = workbook.active
    rows = sheet.iter_rows(values_only=True)
    header = next(rows, None)
    expected_headers = ("kod", "Ad", "birim", "stok", "kritik stok", "urun aciklamasi")
    expected_header_keys = [_header_key(value) for value in expected_headers]

    if header is None:
        raise ExcelImportError("Excel dosyasi bos.")

    actual_header_keys = [_header_key(value) for value in header[: len(expected_headers)]]
    if actual_header_keys != expected_header_keys:
        raise ExcelImportError(
            "Excel basliklari su sirada olmalidir: kod, Ad, birim, stok, kritik stok, urun aciklamasi"
        )

    existing_codes = {
        row["code"]
        for row in connection.execute("SELECT code FROM products").fetchall()
    }
    seen_codes: set[str] = set()
    products_to_import: list[dict[str, Any]] = []

    for row_number, row in enumerate(rows, start=2):
        values = list(row[: len(expected_headers)])
        if not any(value is not None and str(value).strip() for value in values):
            continue

        code = _normalize_code(values[0] if len(values) > 0 else "")
        name = _normalize_name(values[1] if len(values) > 1 else "")
        unit = _normalize_unit(values[2] if len(values) > 2 else "")

        if not code or not name or not unit:
            raise ExcelImportError(
                f"Kod, Ad ve birim dolu olmalidir. Satir: {row_number}."
            )
        if code in existing_codes:
            raise ExcelImportError(f"Bu kod zaten kayitli: {code}. Satir: {row_number}.")
        if code in seen_codes:
            raise ExcelImportError(f"Excel icinde tekrar eden kod var: {code}. Satir: {row_number}.")

        stock = _parse_non_negative_int(values[3] if len(values) > 3 else None, "Stok", row_number)
        critical_stock = _parse_non_negative_int(
            values[4] if len(values) > 4 else None, "Kritik stok", row_number
        )
        description = _normalize_description(values[5] if len(values) > 5 else "")

        seen_codes.add(code)
        products_to_import.append(
            {
                "code": code,
                "name": name,
                "unit": unit,
                "stock": stock,
                "critical_stock": critical_stock,
                "description": description,
            }
        )

    if not products_to_import:
        raise ExcelImportError("Ice aktarilacak urun bulunamadi.")

    with connection:
        for product in products_to_import:
            cursor = connection.execute(
                """
                INSERT INTO products (
                    code, name, unit, current_stock, critical_stock, description
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    product["code"],
                    product["name"],
                    product["unit"],
                    product["stock"],
                    product["critical_stock"],
                    product["description"],
                ),
            )
            if product["stock"] > 0:
                connection.execute(
                    """
                    INSERT INTO stock_movements (
                        product_id, movement_type, quantity, previous_stock, new_stock, note
                    )
                    VALUES (?, 'IN', ?, 0, ?, 'Excel yukleme')
                    """,
                    (cursor.lastrowid, product["stock"], product["stock"]),
                )

    return len(products_to_import)


def _header_key(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).strip().casefold()
    replacements = {
        "ı": "i",
        "ğ": "g",
        "ü": "u",
        "ş": "s",
        "ö": "o",
        "ç": "c",
    }
    for original, replacement in replacements.items():
        text = text.replace(original, replacement)
    return " ".join(text.split())
