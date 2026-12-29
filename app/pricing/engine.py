import json
import sqlite3
from datetime import date

from ..domain import recipe_details
from .calculator import CostCalculator, ShoppingListOptimizer
from .converter import UnitConverter
from .matcher import ProductMatcher
from .normalizer import IngredientNormalizer
from .pantry import PantryManager
from .providers import MercadonaDataProvider
from .selector import ProductSelector


class RecipeEngine:
    def __init__(self, connection: sqlite3.Connection, provider=None):
        self.connection = connection
        self.provider = provider or MercadonaDataProvider(connection)
        self.converter = UnitConverter()
        self.normalizer = IngredientNormalizer()
        self.matcher = ProductMatcher(self.normalizer, self.converter)
        self.selector = ProductSelector(self.matcher, self.converter)
        self.pantry = PantryManager(connection, self.converter)
        self.calculator = CostCalculator(connection, self.converter, self.pantry, self.selector, self.provider)
        self.optimizer = ShoppingListOptimizer(self.calculator, self.converter, self.normalizer)

    def _recipe(self, recipe_id: int, portions: int | None = None) -> dict:
        row = self.connection.execute("SELECT id, portions FROM recipes WHERE id = ?", (recipe_id,)).fetchone()
        if row is None:
            raise ValueError("Recette introuvable")
        return recipe_details(self.connection, recipe_id, portions)

    def _week_recipes(self, week_start: str) -> list[dict]:
        rows = self.connection.execute(
            """
            SELECT mi.recipe_id, mi.portions FROM menu_items mi
            JOIN menu_slots ms ON ms.id = mi.slot_id WHERE ms.week_start = ?
            """,
            (week_start,),
        ).fetchall()
        return [recipe_details(self.connection, row["recipe_id"], row["portions"]) for row in rows]

    def _persist_calculations(self, result: dict) -> None:
        with self.connection:
            for item in result["items"]:
                self.connection.execute(
                    """
                    INSERT INTO price_calculations
                      (recipe_id, portions, food_id, price_id, unit, needed_qty, stock_qty,
                       to_buy_qty, packages, consumed_cost, basket_cost, remaining_qty, calculated_on, payload)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        result["recipe_id"],
                        result["portions"],
                        item.get("food_id"),
                        item.get("selected_price_id"),
                        item["unit"],
                        item["needed"],
                        item["in_stock"],
                        item["to_buy"],
                        item["packages"],
                        item["consumed_cost"],
                        item["basket_cost"],
                        item["remaining_qty"],
                        date.today().isoformat(),
                        json.dumps(item, ensure_ascii=False),
                    ),
                )

    def recipe_cost(self, recipe_id: int, portions: int | None = None, on_date: date | None = None, persist: bool = False) -> dict:
        recipe = self._recipe(recipe_id, portions)
        result = self.calculator.recipe(recipe, on_date or date.today())
        if persist:
            self._persist_calculations(result)
        return result

    def shopping(self, week_start: str, on_date: date | None = None) -> dict:
        reference = date.fromisoformat(week_start)
        result = self.optimizer.optimize(self._week_recipes(week_start), on_date or reference)
        result["week_start"] = week_start
        result["checks"] = [dict(row) for row in self.connection.execute(
            "SELECT * FROM shopping_checks WHERE week_start = ?", (week_start,)
        )]
        settings = self.connection.execute("SELECT weekly_budget_min, weekly_budget_max FROM nutrition_settings WHERE id = 1").fetchone()
        result["budget_min"] = settings["weekly_budget_min"]
        result["budget_max"] = settings["weekly_budget_max"]
        return result

    def save_shopping_list(self, week_start: str) -> dict:
        result = self.shopping(week_start)
        with self.connection:
            cursor = self.connection.execute(
                "INSERT INTO shopping_lists (week_start, total_cost, status) VALUES (?, ?, 'draft')",
                (week_start, result["basket_cost"]),
            )
            list_id = cursor.lastrowid
            for item in result["items"]:
                self.connection.execute(
                    """
                    INSERT INTO shopping_list_items
                      (list_id, food_id, price_id, name, unit, needed_qty, stock_qty,
                       to_buy_qty, packages, estimated_cost, checked)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
                    """,
                    (
                        list_id,
                        item.get("food_id"),
                        item.get("selected_price_id"),
                        item["name"],
                        item["unit"],
                        item["needed"],
                        item["in_stock"],
                        item["to_buy"],
                        item["packages"],
                        item["estimated_cost"],
                    ),
                )
        result["list_id"] = list_id
        return result

    def product_options(self, food_id: int, on_date: date | None = None) -> list[dict]:
        row = self.connection.execute("SELECT * FROM foods WHERE id = ?", (food_id,)).fetchone()
        if row is None:
            raise ValueError("Aliment introuvable")
        candidates = self.matcher.candidates(dict(row), self.provider.catalog(), on_date or date.today())
        settings = self.connection.execute("SELECT postal_code FROM nutrition_settings WHERE id = 1").fetchone()
        postal_code = settings["postal_code"] if settings else None
        if postal_code:
            candidates = [item for item in candidates if not item.get("postal_code") or item["postal_code"] == postal_code]
        return candidates

    def set_preferred_price(self, food_id: int, price_id: int | None) -> dict:
        food_row = self.connection.execute("SELECT * FROM foods WHERE id = ?", (food_id,)).fetchone()
        if food_row is None:
            raise ValueError("Aliment introuvable")
        food = dict(food_row)
        if price_id is None:
            with self.connection:
                self.connection.execute("DELETE FROM user_product_preferences WHERE food_id = ?", (food_id,))
                self.connection.execute("DELETE FROM product_ingredient_matches WHERE food_id = ? AND selection = 'manual'", (food_id,))
            return {"food_id": food_id, "preferred_price_id": None}
        price_row = self.connection.execute("SELECT * FROM prices WHERE id = ?", (price_id,)).fetchone()
        if price_row is None:
            raise ValueError("Prix introuvable")
        settings = self.connection.execute("SELECT postal_code FROM nutrition_settings WHERE id = 1").fetchone()
        postal_code = settings["postal_code"] if settings else None
        if postal_code and price_row["postal_code"] and price_row["postal_code"] != postal_code:
            raise ValueError("Le prix appartient à une autre zone postale")
        candidates = self.matcher.candidates(food, [dict(price_row)], date.today())
        if not candidates:
            raise ValueError("Ce produit ne peut pas être associé à cet aliment ou son prix est indisponible")
        with self.connection:
            self.connection.execute(
                """
                INSERT INTO product_ingredient_matches (food_id, price_id, compatibility, selection)
                VALUES (?, ?, ?, 'manual')
                ON CONFLICT(food_id, price_id) DO UPDATE SET compatibility = excluded.compatibility, selection = 'manual'
                """,
                (food_id, price_id, candidates[0]["compatibility"]),
            )
            self.connection.execute(
                """
                INSERT INTO user_product_preferences (food_id, preferred_price_id, updated_at)
                VALUES (?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(food_id) DO UPDATE SET preferred_price_id = excluded.preferred_price_id, updated_at = CURRENT_TIMESTAMP
                """,
                (food_id, price_id),
            )
        return {"food_id": food_id, "preferred_price_id": price_id}
