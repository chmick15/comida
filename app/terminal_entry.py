import sqlite3
from datetime import date

from pydantic import ValidationError

from .domain import convert_quantity
from .models import FoodIn, IngredientIn, PriceIn, RecipeIn

IMAGE_FIELDS = (
    "image_url",
    "image_source_url",
    "image_license",
    "image_consulted_on",
    "image_status",
)


class EntryError(ValueError):
    pass


def _model(model, data: dict):
    try:
        return model(**data)
    except ValidationError as error:
        raise EntryError(str(error)) from error


def _iso_date(value: str | None, field: str) -> str:
    if not value:
        raise EntryError(f"{field} est requis")
    try:
        return date.fromisoformat(value).isoformat()
    except (TypeError, ValueError) as error:
        raise EntryError(f"{field} doit être une date ISO") from error


def _food_by_name(connection: sqlite3.Connection, name: str):
    return connection.execute("SELECT * FROM foods WHERE name = ?", (name,)).fetchone()


def _insert_food(connection: sqlite3.Connection, payload: FoodIn):
    values = payload.model_dump()
    values["excluded"] = int(values["excluded"])
    cursor = connection.execute(
        """
        INSERT INTO foods
          (name, category, unit, excluded, exclusion_reason, calories_kcal, protein_g,
           carbs_g, fat_g, nutrient_basis_qty, nutrient_basis_unit, source_id, status, notes,
           image_url, image_source_url, image_license, image_consulted_on, image_status)
        VALUES
          (:name, :category, :unit, :excluded, :exclusion_reason, :calories_kcal, :protein_g,
           :carbs_g, :fat_g, :nutrient_basis_qty, :nutrient_basis_unit, :source_id, :status, :notes,
           :image_url, :image_source_url, :image_license, :image_consulted_on, :image_status)
        """,
        values,
    )
    return connection.execute("SELECT * FROM foods WHERE id = ?", (cursor.lastrowid,)).fetchone()


def _update_image(connection: sqlite3.Connection, food_id: int, payload: FoodIn) -> None:
    connection.execute(
        """
        UPDATE foods SET image_url = :image_url, image_source_url = :image_source_url,
          image_license = :image_license, image_consulted_on = :image_consulted_on,
          image_status = :image_status
        WHERE id = :food_id
        """,
        {**payload.model_dump(), "food_id": food_id},
    )


def _validate_price(connection: sqlite3.Connection, food, data: dict) -> PriceIn:
    price = _model(PriceIn, {**data, "food_id": food["id"]})
    if price.format_qty is None or price.format_unit is None:
        raise EntryError("Le format et son unité sont requis")
    _iso_date(price.consulted_on, "consulted_on")
    try:
        price.validate_dates()
    except ValueError as error:
        raise EntryError(str(error)) from error
    if convert_quantity(1, price.format_unit, food["unit"]) is None:
        raise EntryError(f"Format {price.format_unit} incompatible avec l’unité {food['unit']} de l’aliment")
    return price


def _insert_price(connection: sqlite3.Connection, price: PriceIn) -> tuple[int, bool]:
    values = price.model_dump()
    duplicate = connection.execute(
        """
        SELECT id FROM prices
        WHERE food_id = :food_id AND product_name = :product_name AND brand IS :brand
          AND format_qty = :format_qty AND format_unit = :format_unit
          AND package_price = :package_price AND source_url = :source_url
          AND consulted_on = :consulted_on AND status = :status
        """,
        values,
    ).fetchone()
    if duplicate:
        return duplicate["id"], False
    cursor = connection.execute(
        """
        INSERT INTO prices
          (food_id, product_name, brand, format_qty, format_unit, package_price,
           source_url, consulted_on, status)
        VALUES
          (:food_id, :product_name, :brand, :format_qty, :format_unit, :package_price,
           :source_url, :consulted_on, :status)
        """,
        values,
    )
    return cursor.lastrowid, True


def save_product(connection: sqlite3.Connection, data: dict) -> dict:
    food_data = dict(data.get("food") or {})
    name = food_data.get("name")
    if not name:
        raise EntryError("Le nom de l’aliment est requis")
    existing = _food_by_name(connection, name)
    image_values = {key: food_data[key] for key in IMAGE_FIELDS if food_data.get(key) is not None}
    image_payload = None
    if existing is None:
        food_payload = _model(FoodIn, food_data)
        try:
            food_payload.validate_image()
        except ValueError as error:
            raise EntryError(str(error)) from error
        image_payload = food_payload if any(image_values.values()) else None
    elif image_values:
        image_payload = _model(
            FoodIn,
            {"name": existing["name"], "unit": existing["unit"], **image_values},
        )
        try:
            image_payload.validate_image()
        except ValueError as error:
            raise EntryError(str(error)) from error

    price_id = None
    price_created = False
    with connection:
        if existing is None:
            food = _insert_food(connection, food_payload)
        else:
            food = existing
            if image_payload is not None:
                _update_image(connection, food["id"], image_payload)
        if data.get("price"):
            price = _validate_price(connection, food, data["price"])
            price_id, price_created = _insert_price(connection, price)
    return {
        "food_id": food["id"],
        "food_created": existing is None,
        "price_id": price_id,
        "price_created": price_created,
        "image_updated": image_payload is not None,
    }


def _prepare_recipe(connection: sqlite3.Connection, data: dict) -> RecipeIn:
    raw = dict(data)
    exclusions_confirmed = raw.pop("exclusions_confirmed", False)
    if exclusions_confirmed is not True:
        raise EntryError("exclusions_confirmed doit être true pour confirmer l’absence de viande, poisson et lait de vache")
    raw_ingredients = raw.pop("ingredients", [])
    if not isinstance(raw_ingredients, list) or not raw_ingredients:
        raise EntryError("Au moins un ingrédient est requis")
    ingredients = []
    for index, raw_ingredient in enumerate(raw_ingredients, start=1):
        if not isinstance(raw_ingredient, dict):
            raise EntryError(f"Ingrédient {index} : un objet est requis")
        ingredient_data = dict(raw_ingredient)
        food_name = ingredient_data.pop("food", None)
        if not ingredient_data.get("name") and food_name:
            ingredient_data["name"] = food_name
        if not ingredient_data.get("food_id") and food_name:
            food = _food_by_name(connection, food_name)
            if food:
                ingredient_data["food_id"] = food["id"]
        ingredients.append(_model(IngredientIn, ingredient_data))
    payload = _model(RecipeIn, {**raw, "ingredients": [item.model_dump() for item in ingredients]})
    if not payload.source_url:
        raise EntryError("L’URL de la source de la recette est requise")
    _iso_date(payload.consulted_on, "consulted_on")
    linked_foods = []
    for ingredient in payload.ingredients:
        if not ingredient.food_id:
            continue
        food = connection.execute("SELECT * FROM foods WHERE id = ?", (ingredient.food_id,)).fetchone()
        if food is None:
            raise EntryError(f"Aliment introuvable : {ingredient.food_id}")
        if food["excluded"]:
            raise EntryError(f"Ingrédient exclu : {food['name']} — {food['exclusion_reason']}")
        if convert_quantity(1, ingredient.unit, food["unit"]) is None:
            raise EntryError(f"Unité incompatible pour {food['name']}")
        linked_foods.append(food)
    if len(linked_foods) != len(payload.ingredients) and payload.status == "verified":
        raise EntryError("Une recette avec ingrédients non liés ne peut pas être marquée verified")
    return payload


def _insert_recipe(connection: sqlite3.Connection, payload: RecipeIn) -> int:
    values = payload.model_dump()
    values.pop("ingredients")
    values["favorite"] = int(values["favorite"])
    cursor = connection.execute(
        """
        INSERT INTO recipes
          (name, category, portions, prep_minutes, difficulty, instructions, conservation,
           substitutions, tips, favorite, source_id, source_url, consulted_on, adaptations, status)
        VALUES
          (:name, :category, :portions, :prep_minutes, :difficulty, :instructions, :conservation,
           :substitutions, :tips, :favorite, :source_id, :source_url, :consulted_on, :adaptations, :status)
        """,
        values,
    )
    recipe_id = cursor.lastrowid
    for position, ingredient in enumerate(payload.ingredients):
        connection.execute(
            """
            INSERT INTO recipe_ingredients (recipe_id, food_id, name, quantity, unit, notes, position, optional)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                recipe_id,
                ingredient.food_id,
                ingredient.name,
                ingredient.quantity,
                ingredient.unit,
                ingredient.notes,
                position,
                int(ingredient.optional),
            ),
        )
    return recipe_id


def import_recipes(connection: sqlite3.Connection, payload: dict | list) -> dict:
    recipes = payload.get("recipes") if isinstance(payload, dict) else payload
    if not isinstance(recipes, list) or not recipes:
        raise EntryError("Le JSON doit contenir une liste non vide de recettes")
    prepared = []
    seen = set()
    duplicates = 0
    for index, raw_recipe in enumerate(recipes, start=1):
        if not isinstance(raw_recipe, dict):
            raise EntryError(f"Recette {index} : un objet est requis")
        try:
            recipe = _prepare_recipe(connection, raw_recipe)
        except EntryError as error:
            raise EntryError(f"Recette {index} : {error}") from error
        key = (recipe.name, recipe.source_url)
        existing = connection.execute(
            "SELECT id FROM recipes WHERE name = ? AND source_url = ?", key
        ).fetchone()
        if existing or key in seen:
            duplicates += 1
            continue
        seen.add(key)
        prepared.append(recipe)
    recipe_ids = []
    with connection:
        for recipe in prepared:
            recipe_ids.append(_insert_recipe(connection, recipe))
    return {
        "imported": len(recipe_ids),
        "duplicates": duplicates,
        "recipe_ids": recipe_ids,
    }


def save_recipe(connection: sqlite3.Connection, data: dict) -> dict:
    return import_recipes(connection, [data])
