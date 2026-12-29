import importlib.util
from pathlib import Path

import pytest

from app.database import connect, init_db
from app.terminal_entry import EntryError, import_recipes, save_product, save_recipe

SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "terminal_entry.py"
SPEC = importlib.util.spec_from_file_location("terminal_entry_script", SCRIPT_PATH)
SCRIPT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SCRIPT)
product_interactive = SCRIPT.product_interactive


def open_db(tmp_path):
    path = tmp_path / "nutrition-sport.sqlite3"
    init_db(path)
    return connect(path)


def food_data(name="Riz terminal", **overrides):
    data = {"name": name, "unit": "g", "status": "unverified"}
    data.update(overrides)
    return data


def price_data(**overrides):
    data = {
        "product_name": "Riz Mercadona test",
        "brand": "Hacendado",
        "format_qty": 1,
        "format_unit": "kg",
        "package_price": 2.5,
        "source_url": "https://example.org/riz",
        "consulted_on": "2026-12-28",
        "status": "partial",
    }
    data.update(overrides)
    return data


def recipe_data(**overrides):
    data = {
        "name": "Riz terminal sourcé",
        "source_url": "https://example.org/recette-riz",
        "consulted_on": "2026-12-28",
        "portions": 2,
        "status": "partial",
        "exclusions_confirmed": True,
        "ingredients": [{"food": "Riz terminal", "quantity": 300, "unit": "g"}],
    }
    data.update(overrides)
    return data


def test_product_persists_price_and_image_and_ignores_duplicate(tmp_path):
    connection = open_db(tmp_path)
    try:
        result = save_product(
            connection,
            {
                "food": food_data(
                    image_url="https://images.example.org/riz.jpg",
                    image_source_url="https://example.org/riz-image",
                    image_license="CC0-1.0",
                    image_consulted_on="2026-12-28",
                    image_status="verified",
                ),
                "price": price_data(),
            },
        )
        assert result["food_created"] is True
        assert result["price_created"] is True
        assert result["image_updated"] is True
        food = connection.execute("SELECT * FROM foods WHERE id = ?", (result["food_id"],)).fetchone()
        assert food["image_url"] == "https://images.example.org/riz.jpg"
        assert food["image_license"] == "CC0-1.0"
        assert food["image_status"] == "verified"
        assert connection.execute("SELECT COUNT(*) FROM prices").fetchone()[0] == 1

        duplicate = save_product(connection, {"food": food_data(), "price": price_data()})
        assert duplicate["food_created"] is False
        assert duplicate["price_created"] is False
        assert connection.execute("SELECT COUNT(*) FROM prices").fetchone()[0] == 1
    finally:
        connection.close()


def test_product_rejects_incompatible_unit_without_partial_write(tmp_path):
    connection = open_db(tmp_path)
    try:
        with pytest.raises(EntryError, match="incompatible"):
            save_product(
                connection,
                {"food": food_data("Lait/test", unit="g"), "price": price_data(format_unit="ml")},
            )
        assert connection.execute("SELECT COUNT(*) FROM foods WHERE name = 'Lait/test'").fetchone()[0] == 0
        assert connection.execute("SELECT COUNT(*) FROM prices").fetchone()[0] == 0
    finally:
        connection.close()


def test_product_interactive_records_unconfirmed_product_without_price(tmp_path):
    connection = open_db(tmp_path)
    answers = iter(["Haricot inconnu", "g", "n", "n"])
    try:
        result = product_interactive(connection, input_fn=lambda _: next(answers), output_fn=lambda _: None)
        assert result["food_created"] is True
        food = connection.execute("SELECT * FROM foods WHERE id = ?", (result["food_id"],)).fetchone()
        assert food["status"] == "unavailable"
        assert connection.execute("SELECT COUNT(*) FROM prices").fetchone()[0] == 0
    finally:
        connection.close()


def test_recipe_import_resolves_food_and_is_idempotent(tmp_path):
    connection = open_db(tmp_path)
    try:
        save_product(connection, {"food": food_data()})
        first = save_recipe(connection, recipe_data())
        assert first["imported"] == 1
        recipe_id = first["recipe_ids"][0]
        ingredient = connection.execute(
            "SELECT * FROM recipe_ingredients WHERE recipe_id = ?", (recipe_id,)
        ).fetchone()
        assert ingredient["food_id"] is not None
        assert ingredient["quantity"] == 300
        second = save_recipe(connection, recipe_data())
        assert second["imported"] == 0
        assert second["duplicates"] == 1
        assert connection.execute("SELECT COUNT(*) FROM recipes").fetchone()[0] == 4
    finally:
        connection.close()


def test_recipe_import_rejects_excluded_food_and_rolls_back_batch(tmp_path):
    connection = open_db(tmp_path)
    try:
        save_product(
            connection,
            {"food": food_data("Viande test", excluded=True, exclusion_reason="viande")},
        )
        save_product(connection, {"food": food_data()})
        excluded_recipe = recipe_data(
            name="Recette exclue",
            ingredients=[{"food": "Viande test", "quantity": 100, "unit": "g"}],
        )
        with pytest.raises(EntryError, match="exclu"):
            save_recipe(connection, excluded_recipe)
        valid_recipe = recipe_data(name="Recette valide")
        with pytest.raises(EntryError, match="Recette 2"):
            import_recipes(connection, [valid_recipe, excluded_recipe])
        assert connection.execute("SELECT COUNT(*) FROM recipes WHERE name = 'Recette valide'").fetchone()[0] == 0
    finally:
        connection.close()


def test_unlinked_recipe_cannot_be_marked_verified(tmp_path):
    connection = open_db(tmp_path)
    try:
        unconfirmed = recipe_data()
        unconfirmed.pop("exclusions_confirmed")
        with pytest.raises(EntryError, match="exclusions_confirmed"):
            save_recipe(connection, unconfirmed)
        data = recipe_data(
            ingredients=[{"name": "Ingrédient non lié", "quantity": 100, "unit": "g"}],
            status="verified",
        )
        with pytest.raises(EntryError, match="non liés"):
            save_recipe(connection, data)
        data["status"] = "partial"
        assert save_recipe(connection, data)["imported"] == 1
    finally:
        connection.close()


def test_food_image_requires_date_and_license_for_verified_status(client):
    response = client.post(
        "/api/foods",
        json={"name": "Image invalide", "image_url": "https://example.org/image.jpg"},
    )
    assert response.status_code == 422
    response = client.post(
        "/api/foods",
        json={
            "name": "Image valide",
            "image_url": "https://example.org/image.jpg",
            "image_consulted_on": "2026-12-28",
            "image_status": "verified",
        },
    )
    assert response.status_code == 422
    response = client.post(
        "/api/foods",
        json={
            "name": "Image valide avec licence",
            "image_url": "https://example.org/image.jpg",
            "image_license": "CC0-1.0",
            "image_consulted_on": "2026-12-28",
            "image_status": "verified",
        },
    )
    assert response.status_code == 201
    assert response.json()["image_status"] == "verified"
