import sqlite3
from datetime import date

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile

from ..dependencies import get_db
from ..mercadona_import import MAX_IMPORT_BYTES, ImportFileTooLarge, import_mercadona_prices
from ..pricing.engine import RecipeEngine
from ..domain import (
    calculate_needs,
    convert_quantity,
    generate_menu,
    latest_price,
    price_per_kg_or_l,
    recipe_details,
    shopping_list,
    batch_cook_selection,
)
from ..models import (
    BatchSessionIn,
    CostRequestIn,
    FoodIn,
    LotIn,
    MenuItemIn,
    MenuSlotIn,
    MenuWeekIn,
    MovementIn,
    NutritionSettingsIn,
    PrepareIn,
    PreferredPriceIn,
    PriceIn,
    ProfileIn,
    RecipeIn,
)

router = APIRouter()


def require_row(row, message: str = "Enregistrement introuvable") -> dict:
    if row is None:
        raise HTTPException(status_code=404, detail=message)
    return dict(row)


def validate_ingredients(connection: sqlite3.Connection, ingredients) -> None:
    for ingredient in ingredients:
        if ingredient.food_id and not connection.execute("SELECT 1 FROM foods WHERE id = ?", (ingredient.food_id,)).fetchone():
            raise HTTPException(status_code=422, detail=f"Aliment introuvable : {ingredient.food_id}")


def validate_date(value: str | None, field: str) -> str | None:
    if value is None:
        return None
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError as error:
        raise HTTPException(status_code=422, detail=f"{field} doit être une date ISO") from error


def validate_food(payload: FoodIn) -> None:
    if payload.excluded and not payload.exclusion_reason:
        raise HTTPException(status_code=422, detail="La raison de l’exclusion est requise")
    try:
        payload.validate_image()
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


def get_profile(connection: sqlite3.Connection) -> dict:
    return require_row(connection.execute("SELECT * FROM profile WHERE id = 1").fetchone())


def get_nutrition_settings(connection: sqlite3.Connection) -> dict:
    return require_row(connection.execute("SELECT * FROM nutrition_settings WHERE id = 1").fetchone())


@router.get("/profile")
def read_profile(connection=Depends(get_db)):
    return get_profile(connection)


@router.put("/profile")
def update_profile(payload: ProfileIn, connection=Depends(get_db)):
    validate_date(payload.birth_date, "birth_date")
    if payload.age_years is not None and payload.birth_date:
        birth = date.fromisoformat(payload.birth_date)
        today = date.today()
        calculated_age = today.year - birth.year - ((today.month, today.day) < (birth.month, birth.day))
        if calculated_age != payload.age_years:
            raise HTTPException(status_code=422, detail="L’âge et la date de naissance sont incohérents")
    with connection:
        connection.execute(
            """
            UPDATE profile SET first_name = ?, birth_date = ?, age_years = ?, sex = ?, height_cm = ?,
              weight_kg = ?, general_preferences = ?, updated_at = CURRENT_TIMESTAMP WHERE id = 1
            """,
            (
                payload.first_name,
                payload.birth_date,
                payload.age_years,
                payload.sex,
                payload.height_cm,
                payload.weight_kg,
                payload.general_preferences,
            ),
        )
    return get_profile(connection)


@router.get("/nutrition/settings")
def read_nutrition_settings(connection=Depends(get_db)):
    return get_nutrition_settings(connection)


@router.put("/nutrition/settings")
def update_nutrition_settings(payload: NutritionSettingsIn, connection=Depends(get_db)):
    try:
        payload.validate()
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    with connection:
        connection.execute(
            """
            UPDATE nutrition_settings SET activity_factor = ?, goal = ?, calorie_adjustment_pct = ?,
              manual_calories = ?, protein_pct = ?, carbs_pct = ?, fat_pct = ?,
              manual_protein_g = ?, manual_carbs_g = ?, manual_fat_g = ?,
              weekly_budget_min = ?, weekly_budget_max = ?, auto_deduct_stock = ?, postal_code = ?
            WHERE id = 1
            """,
            (
                payload.activity_factor,
                payload.goal,
                payload.calorie_adjustment_pct,
                payload.manual_calories,
                payload.protein_pct,
                payload.carbs_pct,
                payload.fat_pct,
                payload.manual_protein_g,
                payload.manual_carbs_g,
                payload.manual_fat_g,
                payload.weekly_budget_min,
                payload.weekly_budget_max,
                int(payload.auto_deduct_stock),
                payload.postal_code,
            ),
        )
    return get_nutrition_settings(connection)


@router.get("/nutrition/needs")
def read_needs(connection=Depends(get_db)):
    return calculate_needs(get_profile(connection), get_nutrition_settings(connection))


@router.get("/foods")
def list_foods(connection=Depends(get_db)):
    return [dict(row) for row in connection.execute("SELECT * FROM foods ORDER BY name")]


@router.post("/foods", status_code=201)
def create_food(payload: FoodIn, connection=Depends(get_db)):
    validate_food(payload)
    with connection:
        cursor = connection.execute(
            """
            INSERT INTO foods
              (name, category, unit, excluded, exclusion_reason, calories_kcal, protein_g,
               carbs_g, fat_g, nutrient_basis_qty, nutrient_basis_unit, source_id, status, notes,
               image_url, image_source_url, image_license, image_consulted_on, image_status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.name,
                payload.category,
                payload.unit,
                int(payload.excluded),
                payload.exclusion_reason,
                payload.calories_kcal,
                payload.protein_g,
                payload.carbs_g,
                payload.fat_g,
                payload.nutrient_basis_qty,
                payload.nutrient_basis_unit,
                payload.source_id,
                payload.status,
                payload.notes,
                payload.image_url,
                payload.image_source_url,
                payload.image_license,
                payload.image_consulted_on,
                payload.image_status,
            ),
        )
        food_id = cursor.lastrowid
    return require_row(connection.execute("SELECT * FROM foods WHERE id = ?", (food_id,)).fetchone())


@router.put("/foods/{food_id}")
def update_food(food_id: int, payload: FoodIn, connection=Depends(get_db)):
    require_row(connection.execute("SELECT * FROM foods WHERE id = ?", (food_id,)).fetchone())
    validate_food(payload)
    with connection:
        connection.execute(
            """
            UPDATE foods SET name = ?, category = ?, unit = ?, excluded = ?, exclusion_reason = ?,
              calories_kcal = ?, protein_g = ?, carbs_g = ?, fat_g = ?, nutrient_basis_qty = ?,
              nutrient_basis_unit = ?, source_id = ?, status = ?, notes = ?, image_url = ?,
              image_source_url = ?, image_license = ?, image_consulted_on = ?, image_status = ?
            WHERE id = ?
            """,
            (
                payload.name,
                payload.category,
                payload.unit,
                int(payload.excluded),
                payload.exclusion_reason,
                payload.calories_kcal,
                payload.protein_g,
                payload.carbs_g,
                payload.fat_g,
                payload.nutrient_basis_qty,
                payload.nutrient_basis_unit,
                payload.source_id,
                payload.status,
                payload.notes,
                payload.image_url,
                payload.image_source_url,
                payload.image_license,
                payload.image_consulted_on,
                payload.image_status,
                food_id,
            ),
        )
    return require_row(connection.execute("SELECT * FROM foods WHERE id = ?", (food_id,)).fetchone())


@router.get("/foods/{food_id}/product-options")
def read_product_options(food_id: int, connection=Depends(get_db)):
    try:
        return RecipeEngine(connection).product_options(food_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.put("/foods/{food_id}/preferred-price")
def set_preferred_price(food_id: int, payload: PreferredPriceIn, connection=Depends(get_db)):
    try:
        return RecipeEngine(connection).set_preferred_price(food_id, payload.price_id)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/recipes")
def list_recipes(connection=Depends(get_db)):
    rows = connection.execute("SELECT id, name, category, portions, prep_minutes, difficulty, favorite, status, source_url FROM recipes ORDER BY name").fetchall()
    return [recipe_details(connection, row["id"]) for row in rows]


@router.get("/recipes/{recipe_id}")
def read_recipe(recipe_id: int, portions: int = Query(default=1, gt=0), connection=Depends(get_db)):
    require_row(connection.execute("SELECT id FROM recipes WHERE id = ?", (recipe_id,)).fetchone())
    return recipe_details(connection, recipe_id, portions)


@router.get("/recipes/{recipe_id}/cost")
def read_recipe_cost(recipe_id: int, portions: int | None = Query(default=None, gt=0), connection=Depends(get_db)):
    try:
        return RecipeEngine(connection).recipe_cost(recipe_id, portions)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.post("/recipes/{recipe_id}/cost")
def calculate_recipe_cost(recipe_id: int, payload: CostRequestIn, connection=Depends(get_db)):
    try:
        return RecipeEngine(connection).recipe_cost(recipe_id, payload.portions, persist=True)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.post("/recipes", status_code=201)
def create_recipe(payload: RecipeIn, connection=Depends(get_db)):
    validate_date(payload.consulted_on, "consulted_on")
    validate_ingredients(connection, payload.ingredients)
    with connection:
        cursor = connection.execute(
            """
            INSERT INTO recipes
              (name, category, portions, prep_minutes, difficulty, instructions, conservation,
               substitutions, tips, favorite, source_id, source_url, consulted_on, adaptations, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.name,
                payload.category,
                payload.portions,
                payload.prep_minutes,
                payload.difficulty,
                payload.instructions,
                payload.conservation,
                payload.substitutions,
                payload.tips,
                int(payload.favorite),
                payload.source_id,
                payload.source_url,
                payload.consulted_on,
                payload.adaptations,
                payload.status,
            ),
        )
        recipe_id = cursor.lastrowid
        for index, ingredient in enumerate(payload.ingredients):
            connection.execute(
                """
                INSERT INTO recipe_ingredients (recipe_id, food_id, name, quantity, unit, notes, position, optional)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (recipe_id, ingredient.food_id, ingredient.name, ingredient.quantity, ingredient.unit, ingredient.notes, index, int(ingredient.optional)),
            )
    return recipe_details(connection, recipe_id)


@router.put("/recipes/{recipe_id}")
def update_recipe(recipe_id: int, payload: RecipeIn, connection=Depends(get_db)):
    require_row(connection.execute("SELECT id FROM recipes WHERE id = ?", (recipe_id,)).fetchone())
    validate_date(payload.consulted_on, "consulted_on")
    validate_ingredients(connection, payload.ingredients)
    with connection:
        connection.execute(
            """
            UPDATE recipes SET name = ?, category = ?, portions = ?, prep_minutes = ?, difficulty = ?,
              instructions = ?, conservation = ?, substitutions = ?, tips = ?, favorite = ?, source_id = ?,
              source_url = ?, consulted_on = ?, adaptations = ?, status = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (
                payload.name,
                payload.category,
                payload.portions,
                payload.prep_minutes,
                payload.difficulty,
                payload.instructions,
                payload.conservation,
                payload.substitutions,
                payload.tips,
                int(payload.favorite),
                payload.source_id,
                payload.source_url,
                payload.consulted_on,
                payload.adaptations,
                payload.status,
                recipe_id,
            ),
        )
        connection.execute("DELETE FROM recipe_ingredients WHERE recipe_id = ?", (recipe_id,))
        for index, ingredient in enumerate(payload.ingredients):
            connection.execute(
                """
                INSERT INTO recipe_ingredients (recipe_id, food_id, name, quantity, unit, notes, position, optional)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (recipe_id, ingredient.food_id, ingredient.name, ingredient.quantity, ingredient.unit, ingredient.notes, index, int(ingredient.optional)),
            )
    return recipe_details(connection, recipe_id)


def estimated_lot_value(connection: sqlite3.Connection, lot: dict) -> float | None:
    if lot.get("purchase_price") is None:
        return None
    initial = connection.execute(
        "SELECT COALESCE(SUM(quantity_delta), 0) FROM stock_movements WHERE lot_id = ? AND movement_type = 'purchase'",
        (lot["id"],),
    ).fetchone()[0]
    if initial <= 0:
        initial = lot["quantity"]
    if initial <= 0:
        return None
    return lot["purchase_price"] * lot["quantity"] / initial


@router.get("/stocks")
def list_stocks(connection=Depends(get_db)):
    lots = [dict(row) for row in connection.execute(
        """
        SELECT l.*, f.name AS food_name, f.unit AS food_unit
        FROM inventory_lots l JOIN foods f ON f.id = l.food_id
        ORDER BY l.expiry_date IS NULL, l.expiry_date, f.name
        """
    )]
    for lot in lots:
        lot["movements"] = [dict(row) for row in connection.execute(
            "SELECT * FROM stock_movements WHERE lot_id = ? ORDER BY created_at DESC, id DESC", (lot["id"],)
        )]
        lot["estimated_value"] = estimated_lot_value(connection, lot)
    return lots


@router.post("/stocks", status_code=201)
def create_lot(payload: LotIn, connection=Depends(get_db)):
    food = require_row(connection.execute("SELECT * FROM foods WHERE id = ?", (payload.food_id,)).fetchone(), "Aliment introuvable")
    if convert_quantity(1, payload.unit, food["unit"]) is None:
        raise HTTPException(status_code=422, detail="Unité de lot incompatible avec l’aliment")
    validate_date(payload.purchase_date, "purchase_date")
    validate_date(payload.expiry_date, "expiry_date")
    with connection:
        cursor = connection.execute(
            """
            INSERT INTO inventory_lots
              (food_id, quantity, unit, location, purchase_date, expiry_date, purchase_price)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (payload.food_id, payload.quantity, payload.unit, payload.location, payload.purchase_date, payload.expiry_date, payload.purchase_price),
        )
        lot_id = cursor.lastrowid
        if payload.quantity:
            connection.execute(
                """
                INSERT INTO stock_movements (lot_id, movement_type, quantity_delta, note)
                VALUES (?, 'purchase', ?, 'Quantité initiale')
                """,
                (lot_id, payload.quantity),
            )
    lot = require_row(connection.execute("SELECT * FROM inventory_lots WHERE id = ?", (lot_id,)).fetchone())
    lot["food_name"] = food["name"]
    return lot


@router.post("/stocks/{lot_id}/movements", status_code=201)
def add_movement(lot_id: int, payload: MovementIn, connection=Depends(get_db)):
    lot = require_row(connection.execute("SELECT * FROM inventory_lots WHERE id = ?", (lot_id,)).fetchone())
    try:
        payload.validate()
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    new_quantity = lot["quantity"] + payload.quantity_delta
    if new_quantity < 0:
        raise HTTPException(status_code=409, detail="La quantité ne peut pas devenir négative")
    with connection:
        connection.execute("UPDATE inventory_lots SET quantity = ? WHERE id = ?", (new_quantity, lot_id))
        cursor = connection.execute(
            """
            INSERT INTO stock_movements (lot_id, recipe_id, movement_type, quantity_delta, note)
            VALUES (?, ?, ?, ?, ?)
            """,
            (lot_id, payload.recipe_id, payload.movement_type, payload.quantity_delta, payload.note),
        )
    return {"lot_id": lot_id, "quantity": new_quantity, "movement_id": cursor.lastrowid}


@router.delete("/stocks/{lot_id}", status_code=204)
def delete_lot(lot_id: int, connection=Depends(get_db)):
    lot = require_row(connection.execute("SELECT * FROM inventory_lots WHERE id = ?", (lot_id,)).fetchone())
    if lot["quantity"] != 0:
        raise HTTPException(status_code=409, detail="Seul un lot de quantité nulle peut être supprimé")
    with connection:
        connection.execute("DELETE FROM inventory_lots WHERE id = ?", (lot_id,))
    return None


def deduct_recipe(connection: sqlite3.Connection, recipe_id: int, portions: int, strict: bool) -> dict:
    recipe = recipe_details(connection, recipe_id, portions)
    deductions = []
    warnings = []
    if strict:
        for ingredient in recipe["ingredients"]:
            if not ingredient["food_id"]:
                warnings.append(f"{ingredient['name']} : aucun aliment lié")
                continue
            available = 0.0
            for lot in connection.execute(
                "SELECT * FROM inventory_lots WHERE food_id = ? AND quantity > 0 AND (expiry_date IS NULL OR expiry_date >= ?)",
                (ingredient["food_id"], date.today().isoformat()),
            ):
                converted = convert_quantity(lot["quantity"], lot["unit"], ingredient["unit"])
                if converted is not None:
                    available += converted
            if available + 0.0001 < ingredient["scaled_quantity"]:
                warnings.append(
                    f"{ingredient['name']} : {ingredient['scaled_quantity']:.3f} {ingredient['unit']} requis, "
                    f"{available:.3f} {ingredient['unit']} disponible"
                )
        if warnings:
            raise HTTPException(status_code=409, detail={"message": "Stock insuffisant", "warnings": warnings})
    with connection:
        for ingredient in recipe["ingredients"]:
            food_id = ingredient["food_id"]
            if not food_id:
                warnings.append(f"{ingredient['name']} : aucun aliment lié")
                continue
            remaining = ingredient["scaled_quantity"]
            lots = connection.execute(
                """
                SELECT * FROM inventory_lots WHERE food_id = ? AND quantity > 0
                  AND (expiry_date IS NULL OR expiry_date >= ?)
                ORDER BY expiry_date IS NULL, expiry_date, purchase_date, id
                """,
                (food_id, date.today().isoformat()),
            ).fetchall()
            for lot in lots:
                if remaining <= 0:
                    break
                remaining_in_lot_unit = convert_quantity(remaining, ingredient["unit"], lot["unit"])
                if remaining_in_lot_unit is None:
                    continue
                taken_in_lot_unit = min(remaining_in_lot_unit, lot["quantity"])
                if taken_in_lot_unit <= 0:
                    continue
                new_quantity = lot["quantity"] - taken_in_lot_unit
                connection.execute("UPDATE inventory_lots SET quantity = ? WHERE id = ?", (new_quantity, lot["id"]))
                connection.execute(
                    """
                    INSERT INTO stock_movements (lot_id, recipe_id, movement_type, quantity_delta, note)
                    VALUES (?, ?, 'consumption', ?, ?)
                    """,
                    (lot["id"], recipe_id, -taken_in_lot_unit, f"Recette {recipe['name']} — {portions} portion(s)"),
                )
                deductions.append({"lot_id": lot["id"], "quantity": taken_in_lot_unit, "unit": lot["unit"]})
                remaining -= convert_quantity(taken_in_lot_unit, lot["unit"], ingredient["unit"])
            if remaining > 0.0001:
                warnings.append(f"{ingredient['name']} : {remaining:.3f} {ingredient['unit']} indisponible")
    return {"recipe_id": recipe_id, "portions": portions, "deductions": deductions, "warnings": warnings}


def record_recipe_history(connection: sqlite3.Connection, recipe_id: int, portions: int, action: str) -> None:
    with connection:
        connection.execute(
            "INSERT INTO recipe_history (recipe_id, portions, action, performed_on) VALUES (?, ?, ?, ?)",
            (recipe_id, portions, action, date.today().isoformat()),
        )


@router.get("/recipes/{recipe_id}/history")
def recipe_history(recipe_id: int, connection=Depends(get_db)):
    require_row(connection.execute("SELECT id FROM recipes WHERE id = ?", (recipe_id,)).fetchone())
    return [dict(row) for row in connection.execute(
        "SELECT * FROM recipe_history WHERE recipe_id = ? ORDER BY performed_on DESC, id DESC", (recipe_id,)
    )]


@router.post("/recipes/{recipe_id}/prepare")
def prepare_recipe(recipe_id: int, payload: PrepareIn, connection=Depends(get_db)):
    require_row(connection.execute("SELECT id FROM recipes WHERE id = ?", (recipe_id,)).fetchone())
    result = deduct_recipe(connection, recipe_id, payload.portions, True)
    record_recipe_history(connection, recipe_id, payload.portions, "prepare")
    return result


def ensure_week(connection: sqlite3.Connection, week_start: str) -> None:
    validate_date(week_start, "week_start")
    connection.execute("INSERT OR IGNORE INTO menu_weeks (week_start, mode) VALUES (?, 'manual')", (week_start,))
    connection.commit()


def week_slots(connection: sqlite3.Connection, week_start: str) -> list[dict]:
    return [dict(row) for row in connection.execute(
        "SELECT * FROM menu_slots WHERE week_start = ? ORDER BY day_of_week, time, id", (week_start,)
    )]


@router.get("/menu")
def read_menu(week_start: str = Query(), connection=Depends(get_db)):
    ensure_week(connection, week_start)
    week = require_row(connection.execute("SELECT * FROM menu_weeks WHERE week_start = ?", (week_start,)).fetchone())
    slots = []
    for slot in week_slots(connection, week_start):
        item = connection.execute("SELECT * FROM menu_items WHERE slot_id = ?", (slot["id"],)).fetchone()
        slot["item"] = dict(item) if item else None
        if item:
            slot["recipe"] = recipe_details(connection, item["recipe_id"], item["portions"])
        slots.append(slot)
    return {"week_start": week_start, "mode": week["mode"], "slots": slots}


@router.put("/menu/week")
def update_menu_week(payload: MenuWeekIn, connection=Depends(get_db)):
    validate_date(payload.week_start, "week_start")
    ensure_week(connection, payload.week_start)
    with connection:
        connection.execute("UPDATE menu_weeks SET mode = ?, updated_at = CURRENT_TIMESTAMP WHERE week_start = ?", (payload.mode, payload.week_start))
    return {"week_start": payload.week_start, "mode": payload.mode}


@router.post("/menu/slots", status_code=201)
def create_slot(week_start: str = Query(), payload: MenuSlotIn | None = None, connection=Depends(get_db)):
    ensure_week(connection, week_start)
    if payload is None:
        raise HTTPException(status_code=422, detail="Corps de requête requis")
    with connection:
        cursor = connection.execute(
            """
            INSERT INTO menu_slots (week_start, day_of_week, slot_key, label, time, enabled)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (week_start, payload.day_of_week, payload.slot_key, payload.label, payload.time, int(payload.enabled)),
        )
    return require_row(connection.execute("SELECT * FROM menu_slots WHERE id = ?", (cursor.lastrowid,)).fetchone())


@router.put("/menu/slots/{slot_id}")
def update_slot(slot_id: int, payload: MenuSlotIn, connection=Depends(get_db)):
    require_row(connection.execute("SELECT id FROM menu_slots WHERE id = ?", (slot_id,)).fetchone())
    with connection:
        connection.execute(
            "UPDATE menu_slots SET day_of_week = ?, slot_key = ?, label = ?, time = ?, enabled = ? WHERE id = ?",
            (payload.day_of_week, payload.slot_key, payload.label, payload.time, int(payload.enabled), slot_id),
        )
    return require_row(connection.execute("SELECT * FROM menu_slots WHERE id = ?", (slot_id,)).fetchone())


@router.delete("/menu/slots/{slot_id}", status_code=204)
def delete_slot(slot_id: int, connection=Depends(get_db)):
    require_row(connection.execute("SELECT id FROM menu_slots WHERE id = ?", (slot_id,)).fetchone())
    validated = connection.execute(
        "SELECT 1 FROM menu_items WHERE slot_id = ? AND validated = 1", (slot_id,)
    ).fetchone()
    if validated:
        raise HTTPException(status_code=409, detail="Un créneau validé ne peut pas être supprimé")
    with connection:
        connection.execute("DELETE FROM menu_slots WHERE id = ?", (slot_id,))
    return None


@router.post("/menu/generate")
def generate_weekly_menu(payload: MenuWeekIn, connection=Depends(get_db)):
    if payload.mode in {"manual", "free"}:
        raise HTTPException(status_code=409, detail="Les modes manuel et libre nécessitent une sélection personnelle")
    ensure_week(connection, payload.week_start)
    with connection:
        connection.execute("UPDATE menu_weeks SET mode = ? WHERE week_start = ?", (payload.mode, payload.week_start))
    slots = week_slots(connection, payload.week_start)
    if not any(slot["enabled"] for slot in slots):
        raise HTTPException(status_code=409, detail="Configurez au moins un créneau de repas")
    recipes = [recipe_details(connection, row["id"]) for row in connection.execute("SELECT id FROM recipes")]
    lots = [dict(row) for row in connection.execute("SELECT * FROM inventory_lots") if not row["expiry_date"] or row["expiry_date"] >= payload.week_start]
    food_ids = [row["id"] for row in connection.execute("SELECT id FROM foods")]
    prices = {food_id: latest_price(connection, food_id, date.fromisoformat(payload.week_start)) for food_id in food_ids}
    settings = get_nutrition_settings(connection)
    try:
        items = generate_menu(
            slots,
            recipes,
            payload.mode,
            payload.week_start,
            lots=lots,
            prices=prices,
            budget_max=settings["weekly_budget_max"],
        )
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    with connection:
        connection.execute(
            """
            DELETE FROM menu_items WHERE generated = 1 AND validated = 0 AND slot_id IN (
              SELECT id FROM menu_slots WHERE week_start = ?
            )
            """,
            (payload.week_start,),
        )
        for item in items:
            existing = connection.execute("SELECT * FROM menu_items WHERE slot_id = ?", (item["slot_id"],)).fetchone()
            if existing and existing["validated"]:
                continue
            if existing:
                connection.execute(
                    "UPDATE menu_items SET recipe_id = ?, portions = ?, mode = ?, generated = 1 WHERE id = ?",
                    (item["recipe_id"], item["portions"], item["mode"], existing["id"]),
                )
            else:
                connection.execute(
                    """
                    INSERT INTO menu_items (slot_id, recipe_id, portions, mode, generated)
                    VALUES (?, ?, ?, ?, 1)
                    """,
                    (item["slot_id"], item["recipe_id"], item["portions"], item["mode"]),
                )
    return read_menu(payload.week_start, connection)


@router.put("/menu/items/{item_id}")
def update_menu_item(item_id: int, payload: MenuItemIn, connection=Depends(get_db)):
    item = require_row(connection.execute("SELECT * FROM menu_items WHERE id = ?", (item_id,)).fetchone())
    require_row(connection.execute("SELECT id FROM recipes WHERE id = ?", (payload.recipe_id,)).fetchone(), "Recette introuvable")
    with connection:
        connection.execute(
            "UPDATE menu_items SET recipe_id = ?, portions = ?, generated = 0 WHERE id = ?",
            (payload.recipe_id, payload.portions, item_id),
        )
    return require_row(connection.execute("SELECT * FROM menu_items WHERE id = ?", (item_id,)).fetchone())


@router.post("/menu/items/{item_id}/validate")
def validate_menu_item(item_id: int, connection=Depends(get_db)):
    item = require_row(connection.execute("SELECT * FROM menu_items WHERE id = ?", (item_id,)).fetchone())
    settings = get_nutrition_settings(connection)
    with connection:
        connection.execute(
            "UPDATE menu_items SET validated = 1, validated_on = ? WHERE id = ?",
            (date.today().isoformat(), item_id),
        )
    result = {"item_id": item_id, "validated": True, "stock": None}
    if settings["auto_deduct_stock"]:
        result["stock"] = deduct_recipe(connection, item["recipe_id"], item["portions"], False)
    record_recipe_history(connection, item["recipe_id"], item["portions"], "menu_validation")
    return result


@router.get("/prices")
def list_prices(food_id: int | None = None, connection=Depends(get_db)):
    if food_id:
        rows = connection.execute("SELECT * FROM prices WHERE food_id = ? ORDER BY consulted_on DESC, id DESC", (food_id,))
    else:
        rows = connection.execute("SELECT * FROM prices ORDER BY consulted_on DESC, id DESC")
    result = []
    for row in rows:
        price = dict(row)
        price["price_per_kg_or_l"] = price_per_kg_or_l(price)
        result.append(price)
    return result


@router.post("/prices", status_code=201)
def create_price(payload: PriceIn, connection=Depends(get_db)):
    food = require_row(connection.execute("SELECT * FROM foods WHERE id = ?", (payload.food_id,)).fetchone(), "Aliment introuvable")
    if payload.format_qty and payload.format_unit and convert_quantity(1, payload.format_unit, food["unit"]) is None:
        raise HTTPException(status_code=422, detail="Format de prix incompatible avec l’aliment")
    try:
        payload.validate_dates()
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    with connection:
        cursor = connection.execute(
            """
            INSERT INTO prices
              (food_id, product_name, brand, format_qty, format_unit, package_price, source_url,
               consulted_on, status, currency, postal_code, availability, promo_price, valid_from,
               valid_to, external_id)
            VALUES
              (:food_id, :product_name, :brand, :format_qty, :format_unit, :package_price, :source_url,
               :consulted_on, :status, :currency, :postal_code, :availability, :promo_price, :valid_from,
               :valid_to, :external_id)
            """,
            payload.model_dump(),
        )
    return require_row(connection.execute("SELECT * FROM prices WHERE id = ?", (cursor.lastrowid,)).fetchone())


@router.post("/imports/mercadona/prices")
async def import_mercadona_prices_route(
    file: UploadFile = File(...),
    source_url: str | None = Form(None),
    consulted_on: str | None = Form(None),
    status: str = Form("partial"),
    connection=Depends(get_db),
):
    content = await file.read(MAX_IMPORT_BYTES + 1)
    try:
        return import_mercadona_prices(
            connection,
            file.filename or "",
            content,
            default_source_url=source_url or None,
            default_consulted_on=consulted_on or None,
            default_status=status or "partial",
        )
    except ImportFileTooLarge as error:
        raise HTTPException(status_code=413, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/shopping/optimized")
def read_optimized_shopping(week_start: str = Query(), connection=Depends(get_db)):
    ensure_week(connection, week_start)
    result = RecipeEngine(connection).shopping(week_start)
    lots = [dict(row) for row in connection.execute("SELECT * FROM inventory_lots") if not row["expiry_date"] or row["expiry_date"] >= week_start]
    values = [estimated_lot_value(connection, lot) for lot in lots]
    result["stock_value"] = round(sum(value for value in values if value is not None), 2) if any(value is not None for value in values) else None
    return result


@router.post("/shopping/lists", status_code=201)
def create_optimized_shopping_list(week_start: str = Query(), connection=Depends(get_db)):
    ensure_week(connection, week_start)
    return RecipeEngine(connection).save_shopping_list(week_start)


@router.get("/shopping")
def read_shopping(week_start: str = Query(), connection=Depends(get_db)):
    ensure_week(connection, week_start)
    recipes = []
    for row in connection.execute(
        """
        SELECT mi.recipe_id, mi.portions FROM menu_items mi
        JOIN menu_slots ms ON ms.id = mi.slot_id WHERE ms.week_start = ?
        """,
        (week_start,),
    ):
        recipes.append(recipe_details(connection, row["recipe_id"], row["portions"]))
    lots = [dict(row) for row in connection.execute("SELECT * FROM inventory_lots") if not row["expiry_date"] or row["expiry_date"] >= week_start]
    food_ids = [row["id"] for row in connection.execute("SELECT id FROM foods")]
    prices = {food_id: latest_price(connection, food_id, date.fromisoformat(week_start)) for food_id in food_ids}
    result = shopping_list(recipes, lots, prices)
    values = [estimated_lot_value(connection, lot) for lot in lots]
    result["stock_value"] = round(sum(value for value in values if value is not None), 2) if any(value is not None for value in values) else None
    for item in result["items"]:
        food_id = item["food_id"]
        if not food_id:
            item["alternatives"] = []
            continue
        current = prices.get(food_id)
        current_unit_price = price_per_kg_or_l(current) if current else None
        alternatives = []
        for row in connection.execute(
            """
            SELECT * FROM prices
            WHERE food_id = ? AND status NOT IN ('obsolete', 'unavailable')
              AND availability != 'unavailable'
              AND (valid_from IS NULL OR valid_from <= ?)
              AND (valid_to IS NULL OR valid_to >= ?)
            ORDER BY consulted_on DESC, id DESC
            """,
            (food_id, week_start, week_start),
        ):
            candidate = dict(row)
            if current and candidate["id"] == current["id"]:
                continue
            unit_price = price_per_kg_or_l(candidate)
            if unit_price is None or (current_unit_price is not None and unit_price >= current_unit_price):
                continue
            alternatives.append({
                "id": candidate["id"],
                "product_name": candidate["product_name"],
                "brand": candidate["brand"],
                "format_qty": candidate["format_qty"],
                "format_unit": candidate["format_unit"],
                "package_price": candidate["package_price"],
                "price_per_kg_or_l": unit_price,
                "source_url": candidate["source_url"],
                "consulted_on": candidate["consulted_on"],
                "status": candidate["status"],
            })
        item["alternatives"] = alternatives[:3]
    result["week_start"] = week_start
    result["checks"] = [dict(row) for row in connection.execute("SELECT * FROM shopping_checks WHERE week_start = ?", (week_start,))]
    settings = get_nutrition_settings(connection)
    result["budget_min"] = settings["weekly_budget_min"]
    result["budget_max"] = settings["weekly_budget_max"]
    return result


@router.post("/shopping/check")
def check_shopping(week_start: str = Query(), food_id: int = Query(), checked: bool = Query(), connection=Depends(get_db)):
    with connection:
        connection.execute(
            """
            INSERT INTO shopping_checks (week_start, food_id, checked) VALUES (?, ?, ?)
            ON CONFLICT(week_start, food_id) DO UPDATE SET checked = excluded.checked
            """,
            (week_start, food_id, int(checked)),
        )
    return {"week_start": week_start, "food_id": food_id, "checked": checked}


@router.get("/batch-sessions")
def list_batch_sessions(connection=Depends(get_db)):
    sessions = []
    for row in connection.execute("SELECT * FROM batch_sessions ORDER BY session_date DESC, id DESC"):
        session = dict(row)
        session["recipes"] = [dict(item) for item in connection.execute(
            """
            SELECT r.id, r.name, b.portions FROM batch_session_recipes b
            JOIN recipes r ON r.id = b.recipe_id WHERE b.session_id = ?
            """,
            (session["id"],),
        )]
        sessions.append(session)
    return sessions


@router.post("/batch-sessions/optimize")
def optimize_batch(payload: BatchSessionIn, connection=Depends(get_db)):
    recipes = [recipe_details(connection, recipe_id) for recipe_id in payload.recipe_ids] if payload.recipe_ids else [
        recipe_details(connection, row["id"]) for row in connection.execute("SELECT id FROM recipes")
    ]
    return batch_cook_selection(recipes, payload.available_minutes)


@router.post("/batch-sessions", status_code=201)
def create_batch_session(payload: BatchSessionIn, connection=Depends(get_db)):
    validate_date(payload.session_date, "session_date")
    with connection:
        cursor = connection.execute(
            "INSERT INTO batch_sessions (session_date, available_minutes, notes) VALUES (?, ?, ?)",
            (payload.session_date, payload.available_minutes, payload.notes),
        )
        for recipe_id in payload.recipe_ids:
            require_row(connection.execute("SELECT id FROM recipes WHERE id = ?", (recipe_id,)).fetchone(), "Recette introuvable")
            connection.execute(
                "INSERT INTO batch_session_recipes (session_id, recipe_id, portions) VALUES (?, ?, ?)",
                (cursor.lastrowid, recipe_id, payload.portions),
            )
    for recipe_id in payload.recipe_ids:
        record_recipe_history(connection, recipe_id, payload.portions, "batch")
    return require_row(connection.execute("SELECT * FROM batch_sessions WHERE id = ?", (cursor.lastrowid,)).fetchone())
