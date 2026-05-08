from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook

from db import initialize_database
from services import (
    DuplicateProductCodeError,
    ExcelImportError,
    InsufficientStockError,
    ValidationError,
    adjust_stock,
    create_product,
    import_products_from_excel,
    list_products,
    list_recent_movements,
    update_product,
)


class ServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.connection = sqlite3.connect(":memory:")
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")
        initialize_database(self.connection)

    def tearDown(self) -> None:
        self.connection.close()

    def test_create_product_requires_code_and_name(self) -> None:
        with self.assertRaises(ValidationError):
            create_product(self.connection, "", "Kalem")
        with self.assertRaises(ValidationError):
            create_product(self.connection, "KLM-1", "")

    def test_create_product_rejects_duplicate_code(self) -> None:
        create_product(self.connection, "abc", "Urun")
        with self.assertRaises(DuplicateProductCodeError):
            create_product(self.connection, "ABC", "Baska Urun")

    def test_create_product_stores_unit(self) -> None:
        product = create_product(self.connection, "KLM-1", "Kalem", "Kutu", 5, "Mavi")

        self.assertEqual(product.unit, "kutu")
        self.assertEqual(product.critical_stock, 5)
        self.assertEqual(product.description, "Mavi")

    def test_update_product_changes_editable_fields(self) -> None:
        product = create_product(self.connection, "KLM-1", "Kalem", "Adet")

        updated = update_product(
            self.connection,
            product.id,
            "KLM-2",
            "Tukenmez Kalem",
            "Kutu",
            7,
            "Siyah",
        )

        self.assertEqual(updated.code, "KLM-2")
        self.assertEqual(updated.name, "Tukenmez Kalem")
        self.assertEqual(updated.unit, "kutu")
        self.assertEqual(updated.critical_stock, 7)
        self.assertEqual(updated.description, "Siyah")

    def test_update_product_rejects_duplicate_code(self) -> None:
        first = create_product(self.connection, "A", "A Urunu")
        create_product(self.connection, "B", "B Urunu")

        with self.assertRaises(DuplicateProductCodeError):
            update_product(self.connection, first.id, "B", "A Urunu", "Adet", 0, "")

    def test_stock_increases_and_records_movement(self) -> None:
        product = create_product(self.connection, "KLM-1", "Kalem")

        movement = adjust_stock(self.connection, product.id, "IN", 10, "Ilk giris")

        self.assertEqual(movement.previous_stock, 0)
        self.assertEqual(movement.new_stock, 10)
        self.assertEqual(movement.note, "Ilk giris")

    def test_stock_out_decreases_and_records_movement(self) -> None:
        product = create_product(self.connection, "KLM-1", "Kalem")
        adjust_stock(self.connection, product.id, "IN", 10)

        movement = adjust_stock(self.connection, product.id, "OUT", 4)

        self.assertEqual(movement.previous_stock, 10)
        self.assertEqual(movement.new_stock, 6)

    def test_stock_out_cannot_exceed_current_stock(self) -> None:
        product = create_product(self.connection, "KLM-1", "Kalem")

        with self.assertRaises(InsufficientStockError):
            adjust_stock(self.connection, product.id, "OUT", 1)

    def test_quantity_must_be_positive(self) -> None:
        product = create_product(self.connection, "KLM-1", "Kalem")

        with self.assertRaises(ValidationError):
            adjust_stock(self.connection, product.id, "IN", 0)
        with self.assertRaises(ValidationError):
            adjust_stock(self.connection, product.id, "OUT", -1)

    def test_product_history_is_filterable(self) -> None:
        first = create_product(self.connection, "A", "A Urunu")
        second = create_product(self.connection, "B", "B Urunu")
        adjust_stock(self.connection, first.id, "IN", 3)
        adjust_stock(self.connection, second.id, "IN", 5)

        first_movements = list_recent_movements(self.connection, product_id=first.id)

        self.assertEqual(len(first_movements), 1)
        self.assertEqual(first_movements[0].product_code, "A")

    def test_import_products_from_excel_accepts_valid_rows(self) -> None:
        path = self._write_workbook(
            [
                ["kod", "Ad", "birim", "stok", "kritik stok", "ürün açıklaması"],
                ["KLM-1", "Kalem", "Adet", 10, 2, "Mavi kalem"],
                ["DEF-1", "Defter", "Kutu", None, None, None],
            ]
        )

        imported_count = import_products_from_excel(self.connection, path)
        products = list_products(self.connection)
        movements = list_recent_movements(self.connection)

        self.assertEqual(imported_count, 2)
        self.assertEqual(len(products), 2)
        self.assertEqual(products[0].current_stock, 0)
        self.assertEqual(products[1].current_stock, 10)
        self.assertEqual(products[1].critical_stock, 2)
        self.assertEqual(products[1].unit, "adet")
        self.assertEqual(products[1].description, "Mavi kalem")
        self.assertEqual(len(movements), 1)

    def test_import_products_from_excel_rejects_missing_required_field_without_writes(self) -> None:
        path = self._write_workbook(
            [
                ["kod", "Ad", "birim", "stok", "kritik stok", "ürün açıklaması"],
                ["KLM-1", "Kalem", "Adet", 10, 2, ""],
                ["DEF-1", "Defter", "", 3, 1, ""],
            ]
        )

        with self.assertRaises(ExcelImportError):
            import_products_from_excel(self.connection, path)

        self.assertEqual(list_products(self.connection), [])

    def test_import_products_from_excel_rejects_wrong_headers(self) -> None:
        path = self._write_workbook(
            [
                ["kod", "Ad", "stok"],
                ["KLM-1", "Kalem", 10],
            ]
        )

        with self.assertRaises(ExcelImportError):
            import_products_from_excel(self.connection, path)

    def _write_workbook(self, rows: list[list[object]]) -> Path:
        workbook = Workbook()
        sheet = workbook.active
        for row in rows:
            sheet.append(row)
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        path = Path(temp_dir.name) / "products.xlsx"
        workbook.save(path)
        workbook.close()
        return path


if __name__ == "__main__":
    unittest.main()
