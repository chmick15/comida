import math
import sqlite3
from datetime import date

from .converter import UnitConverter, effective_package_price
from .normalizer import IngredientNormalizer
from .pantry import PantryManager
from .selector import ProductSelector


def _quantity(value: float | None) -> float | None:
    return round(value, 6) if value is not None else None


def _money(value: float | None) -> float | None:
    return round(value, 2) if value is not None else None


class CostCalculator:
    def __init__(
        self,
        connection: sqlite3.Connection,
        converter: UnitConverter,
        pantry: PantryManager,
        selector: ProductSelector,
        provider,
    ):
        self.connection = connection
        self.converter = converter
        self.pantry = pantry
        self.selector = selector
        self.provider = provider

    def _context(self, food_id: int) -> tuple[int | None, set[int], str | None]:
        preference = self.connection.execute(
            "SELECT preferred_price_id FROM user_product_preferences WHERE food_id = ?", (food_id,)
        ).fetchone()
        manual = self.connection.execute(
            "SELECT price_id FROM product_ingredient_matches WHERE food_id = ? AND selection = 'manual' ORDER BY id DESC LIMIT 1",
            (food_id,),
        ).fetchone()
        preferred_id = preference["preferred_price_id"] if preference else (manual["price_id"] if manual else None)
        rejected = {
            row["price_id"]
            for row in self.connection.execute(
                "SELECT price_id FROM product_ingredient_matches WHERE food_id = ? AND selection = 'rejected'", (food_id,)
            ).fetchall()
        }
        settings = self.connection.execute("SELECT postal_code FROM nutrition_settings WHERE id = 1").fetchone()
        postal_code = settings["postal_code"] if settings else None
        return preferred_id, rejected, postal_code

    def _unknown_item(self, ingredient: dict, food: dict | None, needed: float, unit: str, warning: str) -> dict:
        return {
            "food_id": food["id"] if food else ingredient.get("food_id"),
            "name": ingredient["name"],
            "food_name": food["name"] if food else None,
            "unit": unit,
            "needed": _quantity(needed),
            "in_stock": 0.0,
            "to_buy": _quantity(needed),
            "packages": None,
            "estimated_cost": None,
            "consumed_cost": None,
            "basket_cost": None,
            "remaining_qty": None,
            "cost_per_unit": None,
            "price_status": "unavailable",
            "selected_price": None,
            "selected_price_id": None,
            "product_options": [],
            "alternatives": [],
            "optional": bool(ingredient.get("optional")),
            "required": not bool(ingredient.get("optional")),
            "warnings": [warning],
        }

    def build_item(self, ingredient: dict, food: dict | None, needed: float, target_unit: str, on_date: date, catalog: list[dict]) -> dict:
        if food is None:
            return self._unknown_item(ingredient, None, needed, target_unit, "Ingrédient non lié à un aliment")
        stock, warnings = self.pantry.available(food["id"], target_unit, on_date)
        preferred_id, rejected, postal_code = self._context(food["id"])
        selection = self.selector.select(
            food,
            catalog,
            needed,
            stock,
            on_date,
            preferred_price_id=preferred_id,
            rejected_price_ids=rejected,
            postal_code=postal_code,
        )
        warnings.extend(selection["warnings"])
        selected = selection["selected"]
        if selected and selected.get("availability") != "available":
            warnings.append("Disponibilité du produit non confirmée")
        to_buy = max(0.0, needed - stock)
        item = {
            "food_id": food["id"],
            "name": ingredient["name"],
            "food_name": food["name"],
            "unit": target_unit,
            "needed": _quantity(needed),
            "in_stock": _quantity(stock),
            "to_buy": _quantity(to_buy),
            "packages": None,
            "estimated_cost": None,
            "consumed_cost": None,
            "basket_cost": None,
            "remaining_qty": None,
            "cost_per_unit": None,
            "price_status": selected["status"] if selected else "unavailable",
            "selected_price": selected,
            "selected_price_id": selected["id"] if selected else None,
            "product_options": selection["alternatives"],
            "alternatives": selection["alternatives"],
            "optional": bool(ingredient.get("optional")),
            "required": not bool(ingredient.get("optional")),
            "warnings": warnings,
        }
        if selected is None:
            if to_buy == 0:
                item["packages"] = 0
                item["remaining_qty"] = _quantity(max(0.0, stock - needed))
            return item
        format_qty = self.converter.format_in_unit(selected, target_unit)
        if not format_qty:
            return self._unknown_item(ingredient, food, needed, target_unit, "Conditionnement incompatible")
        packages = math.ceil(to_buy / format_qty) if to_buy > 0 else 0
        basket_cost = packages * effective_package_price(selected)
        consumed_cost = needed * selected["unit_price"]
        remaining = max(0.0, stock - needed) + packages * format_qty - to_buy
        item.update(
            {
                "packages": packages,
                "estimated_cost": _money(basket_cost),
                "consumed_cost": _money(consumed_cost),
                "basket_cost": _money(basket_cost),
                "remaining_qty": _quantity(remaining),
                "cost_per_unit": _quantity(selected["unit_price"]),
            }
        )
        return item

    def recipe(self, recipe: dict, on_date: date) -> dict:
        catalog = self.provider.catalog()
        items = []
        warnings = []
        for ingredient in recipe["ingredients"]:
            food = None
            if ingredient.get("food_id"):
                row = self.connection.execute("SELECT * FROM foods WHERE id = ?", (ingredient["food_id"],)).fetchone()
                food = dict(row) if row else None
            target_unit = food["unit"] if food else ingredient["unit"]
            needed = self.converter.convert(ingredient["scaled_quantity"], ingredient["unit"], target_unit)
            if needed is None:
                warning = f"{ingredient['name']} : conversion impossible vers {target_unit}"
                warnings.append(warning)
                items.append(self._unknown_item(ingredient, food, ingredient["scaled_quantity"], ingredient["unit"], warning))
                continue
            items.append(self.build_item(ingredient, food, needed, target_unit, on_date, catalog))
        required = [item for item in items if item["required"]]
        consumed_complete = all(item["consumed_cost"] is not None for item in required)
        consumed_cost = _money(sum(item["consumed_cost"] for item in required)) if consumed_complete else None
        basket_complete = all(item["basket_cost"] is not None for item in required if item["to_buy"] > 0)
        basket_cost = _money(sum(item["basket_cost"] or 0 for item in required)) if basket_complete else None
        portions = recipe.get("requested_portions") or recipe["portions"]
        warnings.extend(warning for item in items for warning in item["warnings"])
        return {
            "recipe_id": recipe["id"],
            "portions": portions,
            "items": items,
            "consumed_cost": consumed_cost,
            "basket_cost": basket_cost,
            "estimated_spend": _money(sum(item["basket_cost"] or 0 for item in required)),
            "cost_per_portion": _money(consumed_cost / portions) if consumed_cost is not None and portions else None,
            "unknown_prices": sum(1 for item in required if item["to_buy"] > 0 and item["basket_cost"] is None),
            "cost_complete": consumed_complete and basket_complete,
            "warnings": warnings,
        }


class ShoppingListOptimizer:
    def __init__(self, calculator: CostCalculator, converter: UnitConverter, normalizer: IngredientNormalizer):
        self.calculator = calculator
        self.converter = converter
        self.normalizer = normalizer

    def optimize(self, recipes: list[dict], on_date: date) -> dict:
        groups = {}
        warnings = []
        optional_count = 0
        for recipe in recipes:
            for ingredient in recipe["ingredients"]:
                if ingredient.get("optional"):
                    optional_count += 1
                    continue
                food = None
                if ingredient.get("food_id"):
                    row = self.calculator.connection.execute("SELECT * FROM foods WHERE id = ?", (ingredient["food_id"],)).fetchone()
                    food = dict(row) if row else None
                target_unit = food["unit"] if food else ingredient["unit"]
                needed = self.converter.convert(ingredient["scaled_quantity"], ingredient["unit"], target_unit)
                invalid = needed is None
                if invalid:
                    needed = ingredient["scaled_quantity"]
                    target_unit = ingredient["unit"]
                    warnings.append(f"{ingredient['name']} : conversion impossible, ingrédient non chiffré")
                if food is None:
                    key = ("unlinked", self.normalizer.normalize(ingredient["name"]), target_unit)
                elif invalid:
                    key = ("invalid", food["id"], self.normalizer.normalize(ingredient["name"]), target_unit)
                else:
                    key = ("food", food["id"], target_unit)
                group = groups.setdefault(
                    key,
                    {"food": food, "unit": target_unit, "needed": 0.0, "names": set(), "recipe_ids": set(), "invalid": invalid},
                )
                group["needed"] += needed
                group["names"].add(ingredient["name"])
                group["recipe_ids"].add(recipe["id"])
        catalog = self.calculator.provider.catalog()
        items = []
        for group in groups.values():
            ingredient = {"name": " / ".join(sorted(group["names"])), "food_id": group["food"]["id"] if group["food"] else None}
            if group["invalid"]:
                item = self.calculator._unknown_item(
                    ingredient, group["food"], group["needed"], group["unit"], "Conversion impossible"
                )
            else:
                item = self.calculator.build_item(ingredient, group["food"], group["needed"], group["unit"], on_date, catalog)
            item["recipe_ids"] = sorted(group["recipe_ids"])
            items.append(item)
        items.sort(key=lambda item: (item["food_name"] or item["name"]).lower())
        consumed_complete = all(item["consumed_cost"] is not None for item in items)
        consumed_cost = _money(sum(item["consumed_cost"] for item in items)) if consumed_complete else None
        basket_complete = all(item["basket_cost"] is not None for item in items if item["to_buy"] > 0)
        basket_cost = _money(sum(item["basket_cost"] or 0 for item in items)) if basket_complete else None
        total_portions = sum(recipe.get("requested_portions") or recipe["portions"] for recipe in recipes)
        warnings.extend(warning for item in items for warning in item["warnings"])
        return {
            "items": items,
            "estimated_spend": _money(sum(item["basket_cost"] or 0 for item in items)),
            "basket_cost": basket_cost,
            "consumed_cost": consumed_cost,
            "average_cost_per_portion": _money(consumed_cost / total_portions) if consumed_cost is not None and total_portions else None,
            "unknown_prices": sum(1 for item in items if item["to_buy"] > 0 and item["basket_cost"] is None),
            "cost_complete": consumed_complete and basket_complete,
            "optional_ingredients": optional_count,
            "warnings": warnings,
        }
