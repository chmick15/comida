from datetime import date

import pytest

from app.database import connect
from app.pricing.engine import RecipeEngine
from app.pricing.providers import ProviderUnavailable

ON_DATE = date(2026, 12, 29)
WEEK = "2026-12-28"


@pytest.fixture
def engine_client(client):
    connection = connect(client.app.state.db_path)
    try:
        yield client, RecipeEngine(connection), connection
    finally:
        connection.close()


def create_food(client, name, unit="g"):
    response = client.post("/api/foods", json={"name": name, "unit": unit, "status": "verified"})
    assert response.status_code == 201, response.text
    return response.json()


def create_price(client, food_id, product_name, format_qty, format_unit, package_price, **overrides):
    payload = {
        "food_id": food_id,
        "product_name": product_name,
        "format_qty": format_qty,
        "format_unit": format_unit,
        "package_price": package_price,
        "source_url": "https://example.org/price",
        "consulted_on": "2026-12-29",
        "status": "verified",
        "availability": "available",
        "currency": "EUR",
    }
    payload.update(overrides)
    response = client.post("/api/prices", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def create_recipe(client, name, ingredients, portions=1):
    response = client.post(
        "/api/recipes",
        json={
            "name": name,
            "portions": portions,
            "source_url": "https://example.org/recipe",
            "consulted_on": "2026-12-29",
            "status": "partial",
            "ingredients": ingredients,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def add_lot(client, food_id, quantity, unit="g"):
    response = client.post(
        "/api/stocks",
        json={"food_id": food_id, "quantity": quantity, "unit": unit, "location": "cupboard"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def add_menu_recipe(connection, week, recipe_id, slot_key):
    slot = connection.execute(
        "INSERT INTO menu_slots (week_start, day_of_week, slot_key, label) VALUES (?, 0, ?, ?)",
        (week, slot_key, slot_key),
    )
    connection.execute(
        "INSERT INTO menu_items (slot_id, recipe_id, portions, mode) VALUES (?, ?, 1, 'manual')",
        (slot.lastrowid, recipe_id),
    )
    connection.commit()


def test_exact_product_partial_stock_and_no_calculation_write(engine_client):
    client, engine, connection = engine_client
    food = create_food(client, "Riz engine")
    price = create_price(client, food["id"], "Riz blanc engine", 1, "kg", 2.0)
    recipe = create_recipe(
        client,
        "Recette engine riz",
        [{"food_id": food["id"], "name": food["name"], "quantity": 500, "unit": "g"}],
    )
    add_lot(client, food["id"], 200)
    before = connection.execute("SELECT COUNT(*) FROM stock_movements").fetchone()[0]
    result = engine.recipe_cost(recipe["id"], on_date=ON_DATE)
    item = result["items"][0]
    assert item["selected_price_id"] == price["id"]
    assert item["needed"] == 500
    assert item["in_stock"] == 200
    assert item["to_buy"] == 300
    assert item["packages"] == 1
    assert item["basket_cost"] == 2.0
    assert item["consumed_cost"] == 1.0
    assert item["remaining_qty"] == 700
    assert result["cost_per_portion"] == 1.0
    assert connection.execute("SELECT COUNT(*) FROM stock_movements").fetchone()[0] == before


def test_sufficient_stock_and_unit_products(engine_client):
    client, engine, _ = engine_client
    food = create_food(client, "Oeufs engine", "unit")
    price = create_price(client, food["id"], "Boite oeufs engine", 6, "unit", 1.2)
    recipe = create_recipe(
        client,
        "Recette oeufs engine",
        [{"food_id": food["id"], "name": food["name"], "quantity": 2, "unit": "unit"}],
    )
    add_lot(client, food["id"], 10, "unit")
    item = engine.recipe_cost(recipe["id"], on_date=ON_DATE)["items"][0]
    assert item["selected_price_id"] == price["id"]
    assert item["to_buy"] == 0
    assert item["packages"] == 0
    assert item["basket_cost"] == 0
    assert item["consumed_cost"] == 0.4
    assert item["remaining_qty"] == 8


def test_alternatives_and_manual_replacement(engine_client):
    client, engine, _ = engine_client
    food = create_food(client, "Riz alternatives")
    expensive = create_price(client, food["id"], "Riz grand format", 1, "kg", 2.0)
    cheap = create_price(client, food["id"], "Riz petit format", 500, "g", 1.2)
    recipe = create_recipe(
        client,
        "Recette alternatives",
        [{"food_id": food["id"], "name": food["name"], "quantity": 500, "unit": "g"}],
    )
    automatic = engine.recipe_cost(recipe["id"], on_date=ON_DATE)["items"][0]
    assert automatic["selected_price_id"] == cheap["id"]
    assert len(automatic["product_options"]) == 2
    engine.set_preferred_price(food["id"], expensive["id"])
    manual = engine.recipe_cost(recipe["id"], on_date=ON_DATE)["items"][0]
    assert manual["selected_price_id"] == expensive["id"]
    assert manual["selected_price"]["selection_reason"] == "manual"


def test_expired_and_unavailable_prices_are_not_selected(engine_client):
    client, engine, _ = engine_client
    food = create_food(client, "Riz expiré")
    create_price(client, food["id"], "Ancien riz", 1, "kg", 1.0, valid_to="2026-12-28")
    create_price(client, food["id"], "Riz indisponible", 1, "kg", 1.5, availability="unavailable")
    recipe = create_recipe(
        client,
        "Recette prix indisponibles",
        [{"food_id": food["id"], "name": food["name"], "quantity": 500, "unit": "g"}],
    )
    result = engine.recipe_cost(recipe["id"], on_date=ON_DATE)
    assert result["items"][0]["selected_price"] is None
    assert result["unknown_prices"] == 1
    assert result["basket_cost"] is None


def test_multiple_recipes_share_ingredients(engine_client):
    client, engine, connection = engine_client
    food = create_food(client, "Riz mutualise")
    create_price(client, food["id"], "Riz mutualise format", 1, "kg", 2.0)
    first = create_recipe(
        client,
        "Recette mutualise 1",
        [{"food_id": food["id"], "name": food["name"], "quantity": 300, "unit": "g"}],
    )
    second = create_recipe(
        client,
        "Recette mutualise 2",
        [{"food_id": food["id"], "name": food["name"], "quantity": 300, "unit": "g"}],
    )
    add_menu_recipe(connection, WEEK, first["id"], "meal1")
    add_menu_recipe(connection, WEEK, second["id"], "meal2")
    result = engine.shopping(WEEK, on_date=ON_DATE)
    item = next(item for item in result["items"] if item["food_id"] == food["id"])
    assert item["needed"] == 600
    assert item["packages"] == 1
    assert item["basket_cost"] == 2.0
    assert item["consumed_cost"] == 1.2
    assert result["average_cost_per_portion"] == 0.6
    response = client.get(f"/api/shopping/optimized?week_start={WEEK}")
    assert response.status_code == 200, response.text
    saved = client.post(f"/api/shopping/lists?week_start={WEEK}")
    assert saved.status_code == 201, saved.text
    assert saved.json()["list_id"] is not None
    assert connection.execute("SELECT COUNT(*) FROM shopping_lists").fetchone()[0] == 1
    assert connection.execute("SELECT COUNT(*) FROM shopping_list_items").fetchone()[0] >= 1


def test_optional_ingredients_are_excluded_from_obligatory_cart(engine_client):
    client, engine, connection = engine_client
    food = create_food(client, "Riz obligatoire")
    create_price(client, food["id"], "Riz obligatoire format", 1, "kg", 2.0)
    recipe = create_recipe(
        client,
        "Recette optionnelle",
        [
            {"food_id": food["id"], "name": food["name"], "quantity": 300, "unit": "g"},
            {"name": "Ingrédient facultatif", "quantity": 10, "unit": "unit", "optional": True},
        ],
    )
    add_menu_recipe(connection, WEEK, recipe["id"], "optional-meal")
    result = engine.shopping(WEEK, on_date=ON_DATE)
    assert result["optional_ingredients"] == 1
    assert all(item["food_id"] == food["id"] for item in result["items"])
    recipe_result = engine.recipe_cost(recipe["id"], on_date=ON_DATE)
    assert any(item["optional"] for item in recipe_result["items"])
    assert recipe_result["cost_complete"] is True


def test_postal_code_change_changes_selected_price(engine_client):
    client, engine, connection = engine_client
    food = create_food(client, "Riz zone")
    first = create_price(client, food["id"], "Riz zone 28001", 1, "kg", 1.0, postal_code="28001")
    second = create_price(client, food["id"], "Riz zone 28002", 1, "kg", 2.0, postal_code="28002")
    recipe = create_recipe(
        client,
        "Recette zone",
        [{"food_id": food["id"], "name": food["name"], "quantity": 500, "unit": "g"}],
    )
    connection.execute("UPDATE nutrition_settings SET postal_code = '28001' WHERE id = 1")
    connection.commit()
    assert engine.recipe_cost(recipe["id"], on_date=ON_DATE)["items"][0]["selected_price_id"] == first["id"]
    connection.execute("UPDATE nutrition_settings SET postal_code = '28002' WHERE id = 1")
    connection.commit()
    assert engine.recipe_cost(recipe["id"], on_date=ON_DATE)["items"][0]["selected_price_id"] == second["id"]


def test_incompatible_units_and_non_eur_prices_are_not_selected(engine_client):
    client, engine, _ = engine_client
    food = create_food(client, "Riz incompatible")
    other = create_food(client, "Huile incompatible", "ml")
    create_price(client, other["id"], "Riz incompatible", 1, "ml", 1.0)
    create_price(client, food["id"], "Riz en dollars", 1, "kg", 1.0, currency="USD")
    recipe = create_recipe(
        client,
        "Recette incompatible",
        [{"food_id": food["id"], "name": food["name"], "quantity": 500, "unit": "g"}],
    )
    result = engine.recipe_cost(recipe["id"], on_date=ON_DATE)
    assert result["items"][0]["selected_price"] is None
    assert result["unknown_prices"] == 1


def test_cost_endpoint_persists_calculations_and_sync_is_explicitly_unavailable(engine_client):
    client, engine, connection = engine_client
    food = create_food(client, "Riz persistence")
    create_price(client, food["id"], "Riz persistence format", 1, "kg", 2.0)
    recipe = create_recipe(
        client,
        "Recette persistence",
        [{"food_id": food["id"], "name": food["name"], "quantity": 500, "unit": "g"}],
    )
    response = client.post(f"/api/recipes/{recipe['id']}/cost", json={"portions": 1})
    assert response.status_code == 200, response.text
    assert connection.execute("SELECT COUNT(*) FROM price_calculations").fetchone()[0] == 1
    with pytest.raises(ProviderUnavailable):
        engine.provider.synchronize()
