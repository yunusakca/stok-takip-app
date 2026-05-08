from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Product:
    id: int
    code: str
    name: str
    unit: str
    critical_stock: int
    description: str
    current_stock: int
    created_at: str
    updated_at: str


@dataclass(frozen=True)
class StockMovement:
    id: int
    product_id: int
    product_code: str
    product_name: str
    movement_type: str
    quantity: int
    previous_stock: int
    new_stock: int
    note: str
    created_at: str
