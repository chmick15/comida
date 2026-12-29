import json

import pytest


SOURCE = "https://tienda.mercadona.es/product/12345/produit-test"
WEEK = "2026-12-28"


def create_food(client, name, unit="g", complete=False):
    payload = {"name": name, "unit": unit, "status": "verified" if complete else "unverified"}
    if complete:
        payload.update({
            "calories_kcal": 100,
            "protein_g": 5,
            "carbs_g": 10,
            "fat_g": 2,
            "nutrient_basis_qty": 100,
            "nutrient_basis_unit": unit,
        })
    response = client.post("/api/foods", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def upload(client, filename, content, data=None):
    content_type = "application/json" if filename.endswith(".json") else "text/csv"
    return client.post(
        "/api/imports/mercadona/prices",
        data=data or {},
        files={"file": (filename, content, content_type)},
    )


def test_json_import_and_shopping_list_totals(client):
    rice = create_food(client, "Riz import", complete=True)
    lentils = create_food(client, "Lentilles import")
    payload = {
        "prices": [
            {
                "food": rice["name"],
                "product_name": "Riz Hacendado 1 kg",
                "brand": "Hacendado",
                "format_qty": 1,
                "format_unit": "kg",
                "package_price": 2.5,
            },
            {
                "food": lentils["name"],
                "product_name": "Lentilles Hacendado 500 g",
                "format_qty": 500,
                "format_unit": "g",
                "package_price": 1.2,
            },
        ]
    }
    response = upload(
        client,
        "prices.json",
        json.dumps(payload).encode(),
        {"source_url": SOURCE, "consulted_on": WEEK, "status": "verified"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["imported"] == 2
    assert response.json()["duplicates"] == 0
    assert len(client.get("/api/prices").json()) == 2

    recipe_response = client.post(
        "/api/recipes",
        json={
            "name": "Recette import test",
            "portions": 1,
            "favorite": True,
            "ingredients": [
                {"food_id": rice["id"], "name": rice["name"], "quantity": 500, "unit": "g"}
            ],
        },
    )
    assert recipe_response.status_code == 201, recipe_response.text
    recipe = recipe_response.json()
    assert recipe["nutrition_complete"] is True
    slot_response = client.post(
        f"/api/menu/slots?week_start={WEEK}",
        json={"day_of_week": 0, "slot_key": "lunch", "label": "Déjeuner", "time": "12:00"},
    )
    assert slot_response.status_code == 201
    generated = client.post("/api/menu/generate", json={"week_start": WEEK, "mode": "automatic"})
    assert generated.status_code == 200, generated.text
    menu = generated.json()
    assert menu["slots"][0]["item"]["recipe_id"] == recipe["id"]

    shopping = client.get(f"/api/shopping?week_start={WEEK}").json()
    item = next(item for item in shopping["items"] if item["food_id"] == rice["id"])
    assert item["needed"] == 500
    assert item["packages"] == 1
    assert item["estimated_cost"] == 2.5
    assert shopping["estimated_spend"] == 2.5
    assert shopping["consumed_cost"] == 1.25
    assert shopping["unknown_prices"] == 0


@pytest.mark.parametrize("delimiter", [",", ";"])
def test_csv_aliases_and_duplicate_import(client, delimiter):
    food = create_food(client, "Lentilles CSV")
    content = (
        f"aliment{delimiter}produit{delimiter}marque{delimiter}quantite_format{delimiter}unite_format{delimiter}prix{delimiter}url{delimiter}date{delimiter}statut\n"
        f"Lentilles CSV{delimiter}Lentilles Hacendado 500 g{delimiter}Hacendado{delimiter}500{delimiter}g{delimiter}1.29{delimiter}{SOURCE}{delimiter}{WEEK}{delimiter}estimated\n"
    ).encode()
    first = upload(client, "prices.csv", content)
    assert first.status_code == 200, first.text
    assert first.json()["imported"] == 1
    price = first.json()["prices"][0]
    assert price["food_id"] == food["id"]
    assert price["status"] == "estimated"
    assert price["format_qty"] == 500

    second = upload(client, "prices.csv", content)
    assert second.status_code == 200, second.text
    assert second.json()["imported"] == 0
    assert second.json()["duplicates"] == 1
    assert len(client.get("/api/prices").json()) == 1


def test_invalid_import_is_atomic(client):
    food = create_food(client, "Aliment atomic")
    payload = {
        "prices": [
            {
                "food": food["name"],
                "product_name": "Produit valide",
                "format_qty": 500,
                "format_unit": "g",
                "package_price": 1.0,
            },
            {
                "food": food["name"],
                "product_name": "Format incompatible",
                "format_qty": 500,
                "format_unit": "ml",
                "package_price": 1.0,
            },
        ]
    }
    response = upload(
        client,
        "atomic.json",
        json.dumps(payload).encode(),
        {"source_url": SOURCE, "consulted_on": WEEK, "status": "verified"},
    )
    assert response.status_code == 422
    assert "incompatible" in response.json()["detail"]
    assert client.get("/api/prices").json() == []

    invalid_url = upload(
        client,
        "invalid-url.json",
        json.dumps({"prices": [{
            "food": food["name"],
            "product_name": "URL invalide",
            "format_qty": 500,
            "format_unit": "g",
            "package_price": 1.0,
            "source_url": "javascript:alert(1)",
            "consulted_on": WEEK,
            "status": "verified",
        }]}).encode(),
    )
    assert invalid_url.status_code == 422
    assert client.get("/api/prices").json() == []


def test_import_rejects_empty_unknown_and_large_files(client):
    empty = upload(client, "empty.json", b"[]")
    assert empty.status_code == 422
    unknown = upload(client, "unknown.txt", b"food,price\nRiz,1")
    assert unknown.status_code == 422
    large = upload(client, "large.json", b" " * (2 * 1024 * 1024 + 1))
    assert large.status_code == 413


def test_import_preserves_price_zone_and_treats_zones_as_distinct(client):
    food = create_food(client, "Riz zone import")
    payload = {
        "source_url": SOURCE,
        "consulted_on": WEEK,
        "prices": [
            {
                "food": food["name"],
                "product_name": "Riz zone import",
                "format_qty": 1,
                "format_unit": "kg",
                "package_price": 2.0,
                "postal_code": "28001",
                "availability": "available",
                "currency": "EUR",
            },
            {
                "food": food["name"],
                "product_name": "Riz zone import",
                "format_qty": 1,
                "format_unit": "kg",
                "package_price": 2.0,
                "postal_code": "28002",
                "availability": "available",
                "currency": "EUR",
            },
        ],
    }
    response = upload(client, "zones.json", json.dumps(payload).encode())
    assert response.status_code == 200, response.text
    assert response.json()["imported"] == 2
    prices = client.get("/api/prices").json()
    assert {price["postal_code"] for price in prices} == {"28001", "28002"}
    assert all(price["availability"] == "available" for price in prices)
