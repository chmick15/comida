import json
import math
import sqlite3
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from itertools import combinations

MASS_UNITS = {"g": 1.0, "kg": 1000.0}
VOLUME_UNITS = {"ml": 1.0, "l": 1000.0}


def round1(value: float) -> float:
    return float(Decimal(str(value)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def convert_quantity(quantity: float, from_unit: str, to_unit: str) -> float | None:
    if from_unit == to_unit:
        return quantity
    if from_unit in MASS_UNITS and to_unit in MASS_UNITS:
        return quantity * MASS_UNITS[from_unit] / MASS_UNITS[to_unit]
    if from_unit in VOLUME_UNITS and to_unit in VOLUME_UNITS:
        return quantity * VOLUME_UNITS[from_unit] / VOLUME_UNITS[to_unit]
    return None


def calculate_needs(profile: dict, settings: dict, today: date | None = None) -> dict:
    today = today or date.today()
    missing = []
    calories = None
    manual_calories = settings.get("manual_calories")
    bmr = None
    if manual_calories:
        calories = float(manual_calories)
    else:
        required = {
            "âge ou date de naissance": profile.get("age_years") if profile.get("age_years") is not None else profile.get("birth_date"),
            "sexe": profile.get("sex"),
            "taille": profile.get("height_cm"),
            "poids": profile.get("weight_kg"),
            "facteur d’activité": settings.get("activity_factor"),
        }
        missing = [label for label, value in required.items() if value is None]
        if not missing:
            age = profile.get("age_years")
            if age is None:
                birth = date.fromisoformat(profile["birth_date"])
                age = today.year - birth.year - ((today.month, today.day) < (birth.month, birth.day))
            base = 10 * profile["weight_kg"] + 6.25 * profile["height_cm"] - 5 * age
            if profile["sex"] == "male":
                bmr = base + 5
            elif profile["sex"] == "female":
                bmr = base - 161
            else:
                missing.append("sexe female/male requis par Mifflin-St Jeor")
        if not missing:
            adjustment = settings.get("calorie_adjustment_pct")
            if adjustment is None:
                adjustment = {"maintain": 0, "lose": -15, "gain": 10}.get(settings.get("goal"), 0)
            calories = bmr * settings["activity_factor"] * (1 + adjustment / 100)
    if calories is None or calories <= 0:
        return {"status": "unavailable", "calories": None, "missing": missing, "formula": "Mifflin-St Jeor"}
    macros = {}
    macro_missing = []
    for key, manual_key, pct_key in [
        ("protein_g", "manual_protein_g", "protein_pct"),
        ("carbs_g", "manual_carbs_g", "carbs_pct"),
        ("fat_g", "manual_fat_g", "fat_pct"),
    ]:
        if settings.get(manual_key) is not None:
            macros[key] = float(settings[manual_key])
        elif settings.get(pct_key) is not None:
            macros[key] = calories * settings[pct_key] / 100 / {"protein_g": 4, "carbs_g": 4, "fat_g": 9}[key]
        else:
            macro_missing.append(pct_key)
    percentages = [settings.get(key) for key in ("protein_pct", "carbs_pct", "fat_pct")]
    if all(value is not None for value in percentages) and not math.isclose(sum(percentages), 100):
        macro_missing.append("les pourcentages des macronutriments doivent totaliser 100")
    return {
        "status": "estimated",
        "calories": round(calories),
        "bmr": round(bmr) if bmr is not None else None,
        "protein_g": round1(macros["protein_g"]) if "protein_g" in macros else None,
        "carbs_g": round1(macros["carbs_g"]) if "carbs_g" in macros else None,
        "fat_g": round1(macros["fat_g"]) if "fat_g" in macros else None,
        "missing": missing + macro_missing,
        "formula": "Mifflin-St Jeor ; estimation, pas une mesure",
    }


def latest_price(connection: sqlite3.Connection, food_id: int, on_date: date | None = None) -> dict | None:
    reference = (on_date or date.today()).isoformat()
    row = connection.execute(
        """
        SELECT * FROM prices
        WHERE food_id = ? AND status NOT IN ('obsolete', 'unavailable')
          AND availability != 'unavailable'
          AND (valid_from IS NULL OR valid_from <= ?)
          AND (valid_to IS NULL OR valid_to >= ?)
        ORDER BY consulted_on DESC, id DESC LIMIT 1
        """,
        (food_id, reference, reference),
    ).fetchone()
    return dict(row) if row else None


def food_nutrition(food: dict, quantity: float, unit: str) -> dict | None:
    converted = convert_quantity(quantity, unit, food["nutrient_basis_unit"])
    if converted is None:
        return None
    factor = converted / food["nutrient_basis_qty"]
    values = {
        "calories_kcal": food["calories_kcal"],
        "protein_g": food["protein_g"],
        "carbs_g": food["carbs_g"],
        "fat_g": food["fat_g"],
    }
    if any(value is None for value in values.values()):
        return None
    return {key: value * factor for key, value in values.items()}


def current_package_price(price: dict) -> float:
    return price["promo_price"] if price.get("promo_price") is not None else price["package_price"]


def price_cost(price: dict | None, quantity: float, unit: str) -> float | None:
    if not price or not price.get("format_qty"):
        return None
    converted = convert_quantity(quantity, unit, price["format_unit"])
    if converted is None:
        return None
    return current_package_price(price) * converted / price["format_qty"]


def price_per_kg_or_l(price: dict) -> float | None:
    if not price.get("format_qty") or not price.get("format_unit"):
        return None
    package_price = current_package_price(price)
    if price["format_unit"] == "kg":
        return package_price / price["format_qty"]
    if price["format_unit"] == "l":
        return package_price / price["format_qty"]
    if price["format_unit"] == "g":
        return package_price / (price["format_qty"] / 1000)
    if price["format_unit"] == "ml":
        return package_price / (price["format_qty"] / 1000)
    return None


def recipe_details(connection: sqlite3.Connection, recipe_id: int, portions: int | None = None) -> dict:
    recipe = dict(connection.execute("SELECT * FROM recipes WHERE id = ?", (recipe_id,)).fetchone())
    target_portions = portions or recipe["portions"]
    factor = target_portions / recipe["portions"]
    ingredients = []
    totals = {"calories_kcal": 0.0, "protein_g": 0.0, "carbs_g": 0.0, "fat_g": 0.0}
    complete = True
    cost_complete = True
    total_cost = 0.0
    excluded = False
    exclusion_reasons = set()
    for row in connection.execute(
        """
        SELECT i.*, f.name AS food_name, f.unit AS food_unit, f.excluded, f.exclusion_reason,
               f.calories_kcal, f.protein_g, f.carbs_g, f.fat_g,
               f.nutrient_basis_qty, f.nutrient_basis_unit
        FROM recipe_ingredients i LEFT JOIN foods f ON f.id = i.food_id
        WHERE i.recipe_id = ? ORDER BY i.position, i.id
        """,
        (recipe_id,),
    ):
        ingredient = dict(row)
        quantity = ingredient["quantity"] * factor
        ingredient["scaled_quantity"] = quantity
        nutrition = None
        cost = None
        if ingredient["food_id"]:
            food = {
                "nutrient_basis_qty": ingredient["nutrient_basis_qty"],
                "nutrient_basis_unit": ingredient["nutrient_basis_unit"],
                "calories_kcal": ingredient["calories_kcal"],
                "protein_g": ingredient["protein_g"],
                "carbs_g": ingredient["carbs_g"],
                "fat_g": ingredient["fat_g"],
            }
            nutrition = food_nutrition(food, quantity, ingredient["unit"])
            if nutrition:
                for key in totals:
                    totals[key] += nutrition[key]
            else:
                complete = False
            cost = price_cost(latest_price(connection, ingredient["food_id"]), quantity, ingredient["unit"])
            if cost is None:
                cost_complete = False
            else:
                total_cost += cost
            if ingredient["excluded"]:
                excluded = True
                exclusion_reasons.add(ingredient["exclusion_reason"] or "ingrédient exclu")
        else:
            complete = False
            cost_complete = False
        ingredient["nutrition"] = nutrition
        ingredient["estimated_cost"] = cost
        ingredients.append(ingredient)
    recipe.update({
        "requested_portions": target_portions,
        "ingredients": ingredients,
        "nutrition": {key: round(value, 2) if complete else None for key, value in totals.items()},
        "nutrition_complete": complete,
        "estimated_cost": round(total_cost, 2) if cost_complete else None,
        "cost_complete": cost_complete,
        "excluded": excluded,
        "exclusion_reasons": sorted(exclusion_reasons),
    })
    return recipe


def generate_menu(
    slots: list[dict],
    recipes: list[dict],
    mode: str,
    week_start: str,
    lots: list[dict] | None = None,
    prices: dict[int, dict] | None = None,
    budget_max: float = 45,
) -> list[dict]:
    eligible = [recipe for recipe in recipes if not recipe["excluded"] and recipe["ingredients"]]
    if not eligible:
        raise ValueError("Aucune recette compatible avec les exclusions alimentaires")
    lots = lots or []
    prices = prices or {}
    reference_date = date.fromisoformat(week_start)
    enabled_slots = sorted((slot for slot in slots if slot["enabled"]), key=lambda slot: (slot["day_of_week"], slot["time"] or "", slot["id"]))

    def recipe_score(recipe: dict, total_cost: float) -> tuple[float, float, str]:
        score = int(bool(recipe["favorite"])) * 4 + int(recipe["nutrition_complete"]) * 2
        cost = recipe.get("estimated_cost") if recipe.get("cost_complete") else None
        if cost is None:
            score -= 2
        coverage = []
        for ingredient in recipe["ingredients"]:
            if not ingredient["food_id"]:
                continue
            usable = 0.0
            expiring = 0.0
            for lot in lots:
                if lot["food_id"] != ingredient["food_id"]:
                    continue
                expiry = lot.get("expiry_date")
                if expiry and expiry < reference_date.isoformat():
                    continue
                converted = convert_quantity(lot["quantity"], lot["unit"], ingredient["unit"])
                if converted is None:
                    continue
                usable += converted
                if expiry and reference_date.isoformat() <= expiry <= (reference_date + timedelta(days=7)).isoformat():
                    expiring += converted
            needed = ingredient["scaled_quantity"]
            coverage.append(min(1.0, usable / needed) if needed else 0.0)
            if expiring > 0:
                score += 2
            if usable + 0.0001 >= needed:
                score += 1
        if coverage:
            score += sum(coverage) / len(coverage) * 3
        projected_cost = total_cost + (cost or 0)
        if cost is not None and projected_cost > budget_max:
            score -= 50
        score -= (cost or 0) * 0.05
        return score, cost if cost is not None else 1_000_000, recipe["name"].lower()

    selected = []
    recent = []
    total_cost = 0.0
    for slot in enabled_slots:
        candidates = [recipe for recipe in eligible if recipe["id"] not in recent[-2:]] or eligible
        scored = [(recipe_score(recipe, total_cost), recipe) for recipe in candidates]
        scored.sort(key=lambda item: (-item[0][0], item[0][1], item[0][2]))
        recipe = scored[0][1]
        cost = scored[0][0][1]
        if cost != 1_000_000:
            total_cost += cost
        recent.append(recipe["id"])
        selected.append({
            "slot_id": slot["id"],
            "recipe_id": recipe["id"],
            "portions": 1,
            "mode": mode,
            "generated": 1,
            "week_start": week_start,
            "budget_warning": cost != 1_000_000 and total_cost > budget_max,
        })
    return selected


def shopping_list(menu_recipes: list[dict], lots: list[dict], prices: dict[int, dict]) -> dict:
    required = {}
    consumed_cost = 0.0
    consumed_cost_complete = True
    for recipe in menu_recipes:
        if recipe.get("estimated_cost") is not None:
            consumed_cost += recipe["estimated_cost"]
        else:
            consumed_cost_complete = False
        for ingredient in recipe["ingredients"]:
            food_id = ingredient["food_id"]
            name = ingredient["food_name"] or ingredient["name"]
            unit = ingredient["unit"]
            if food_id:
                food_unit = ingredient.get("food_unit") or unit
                converted = convert_quantity(ingredient["scaled_quantity"], unit, food_unit)
                if converted is not None:
                    unit = food_unit
                    quantity = converted
                else:
                    quantity = ingredient["scaled_quantity"]
            else:
                quantity = ingredient["scaled_quantity"]
            key = (food_id, name, unit)
            required[key] = required.get(key, 0.0) + quantity
    items = []
    known_spend = 0.0
    unknown_prices = 0
    for (food_id, name, unit), needed in sorted(required.items(), key=lambda item: (item[0][1] or "", item[0][2])):
        in_stock = 0.0
        if food_id:
            for lot in lots:
                if lot["food_id"] != food_id:
                    continue
                converted = convert_quantity(lot["quantity"], lot["unit"], unit)
                if converted is not None:
                    in_stock += converted
        to_buy = max(0.0, needed - in_stock)
        price = prices.get(food_id) if food_id else None
        packages = None
        cost = None
        if to_buy > 0 and price and price.get("format_qty"):
            format_qty = convert_quantity(price["format_qty"], price["format_unit"], unit)
            if format_qty and format_qty > 0:
                packages = math.ceil(to_buy / format_qty)
                cost = packages * price["package_price"]
                known_spend += cost
        if to_buy > 0 and cost is None:
            unknown_prices += 1
        items.append({
            "food_id": food_id,
            "name": name,
            "unit": unit,
            "needed": round(needed, 3),
            "in_stock": round(in_stock, 3),
            "to_buy": round(to_buy, 3),
            "packages": packages,
            "estimated_cost": round(cost, 2) if cost is not None else None,
            "price_status": price["status"] if price else "unavailable",
        })
    return {
        "items": items,
        "estimated_spend": round(known_spend, 2),
        "unknown_prices": unknown_prices,
        "consumed_cost": round(consumed_cost, 2) if consumed_cost_complete else None,
    }


def batch_cook_selection(recipes: list[dict], available_minutes: int) -> dict:
    candidates = sorted(recipes, key=lambda recipe: (recipe["prep_minutes"] is None, recipe["prep_minutes"] or 9999, recipe["name"]))[:12]
    best = None
    for size in range(1, len(candidates) + 1):
        for combo in combinations(candidates, size):
            if any(recipe["prep_minutes"] is None for recipe in combo):
                continue
            total_minutes = sum(recipe["prep_minutes"] for recipe in combo)
            if total_minutes > available_minutes:
                continue
            ingredient_sets = [{ingredient["name"].lower() for ingredient in recipe["ingredients"]} for recipe in combo]
            shared = len(set.intersection(*ingredient_sets)) if ingredient_sets else 0
            score = shared * 3 + sum(int(bool(recipe["favorite"])) for recipe in combo) - total_minutes / 1000
            signature = tuple(sorted(recipe["id"] for recipe in combo))
            if best is None or score > best[0] or (score == best[0] and signature < best[1]):
                best = (score, signature, combo, total_minutes, shared)
    if best is None:
        return {"recipes": [], "total_minutes": 0, "shared_ingredients": 0}
    return {
        "recipes": [{"id": recipe["id"], "name": recipe["name"], "portions": recipe["portions"]} for recipe in best[2]],
        "total_minutes": best[3],
        "shared_ingredients": best[4],
    }


def equipment_summary(rows: list[dict], total_kit_kg: float) -> dict:
    configured = set()
    max_load = {}
    assembly_load = {}
    recorded_total = 0.0
    for row in rows:
        kind = row["kind"]
        configured.add(kind)
        weight = (row["unit_weight_kg"] or 0) * row["quantity"]
        recorded_total += weight
        max_load[kind] = max_load.get(kind, 0) + weight
        assemblies = row.get("assembly_kinds") or []
        if isinstance(assemblies, str):
            assemblies = json.loads(assemblies or "[]")
        for assembly in assemblies:
            if assembly not in {"barbell", "dumbbell", "kettlebell"}:
                continue
            configured.add(assembly)
            assembly_load[assembly] = assembly_load.get(assembly, 0) + weight
    for kind, weight in assembly_load.items():
        max_load[kind] = max(max_load.get(kind, 0), weight)
    return {
        "configured_kinds": sorted(configured),
        "max_load_by_kind": max_load,
        "assembly_load_by_kind": assembly_load,
        "recorded_total_kg": round(recorded_total, 3),
        "declared_total_kit_kg": total_kit_kg,
        "configuration_complete": recorded_total > 0 or "bodyweight" in configured or "pull-up-bar" in configured,
        "exceeds_declared_total": recorded_total > total_kit_kg,
        "load_basis": "éléments renseignés uniquement ; accessoires non pesés exclus",
    }


def exercise_load_limit(exercise: dict, summary: dict) -> float | None:
    required = {item for item in exercise["equipment"].split(",") if item and item != "bodyweight"}
    if not required:
        return 0.0
    if not required.issubset(set(summary["configured_kinds"])):
        return None
    limits = [summary["declared_total_kit_kg"]]
    for kind in required:
        if kind == "pull-up-bar":
            continue
        limits.append(summary["max_load_by_kind"].get(kind, 0))
    limit = min(limits)
    return limit if limit > 0 else None


def progression_recommendation(
    sessions: list[list[dict]],
    reps_min: int,
    reps_max: int,
    current_weight: float,
    max_load: float | None,
    increment: float,
) -> dict:
    def qualifies(sets: list[dict]) -> bool:
        return bool(sets) and all(
            item["actual_reps"] >= reps_max
            and item.get("rpe") is not None and item["rpe"] <= 7
            and item.get("quality") is not None and item["quality"] >= 4
            for item in sets
        )

    if len(sessions) >= 2 and qualifies(sessions[-1]) and qualifies(sessions[-2]):
        if max_load is not None and current_weight >= max_load:
            return {"weight_kg": current_weight, "reason": "Charge maximale du matériel atteinte"}
        updated = current_weight + increment
        if max_load is not None:
            updated = min(updated, max_load)
        return {
            "weight_kg": round(updated, 3),
            "reason": f"Deux séances consécutives au-dessus de {reps_max} répétitions, RPE ≤ 7 et qualité ≥ 4/5",
        }
    return {"weight_kg": current_weight, "reason": "Conditions de progression non réunies ; charge maintenue"}


def workout_stats(sets: list[dict]) -> dict:
    rpe_values = [item["rpe"] for item in sets if item.get("rpe") is not None]
    return {
        "sets": len(sets),
        "repetitions": sum(item["actual_reps"] for item in sets),
        "volume_kg": round(sum(item["actual_reps"] * item["weight_kg"] for item in sets), 2),
        "average_rpe": round(sum(rpe_values) / len(rpe_values), 2) if rpe_values else None,
    }


def parse_json_fields(row: dict, fields: list[str]) -> dict:
    for field in fields:
        if isinstance(row.get(field), str):
            row[field] = json.loads(row[field])
    return row


def iso_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")
