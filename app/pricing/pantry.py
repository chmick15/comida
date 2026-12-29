import sqlite3
from datetime import date

from .converter import UnitConverter


class PantryManager:
    def __init__(self, connection: sqlite3.Connection, converter: UnitConverter):
        self.connection = connection
        self.converter = converter

    def available(self, food_id: int, target_unit: str, on_date: date) -> tuple[float, list[str]]:
        total = 0.0
        warnings = []
        reference = on_date.isoformat()
        lots = self.connection.execute(
            """
            SELECT * FROM inventory_lots
            WHERE food_id = ? AND quantity > 0
              AND (expiry_date IS NULL OR expiry_date >= ?)
            ORDER BY expiry_date IS NULL, expiry_date, purchase_date, id
            """,
            (food_id, reference),
        ).fetchall()
        for lot in lots:
            converted = self.converter.convert(lot["quantity"], lot["unit"], target_unit)
            if converted is None:
                warnings.append(f"Lot {lot['id']} : unité incompatible, quantité ignorée")
                continue
            total += converted
        return total, warnings
