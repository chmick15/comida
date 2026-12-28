def create_food(client, name, **overrides):
    payload = {
        "name": name,
        "unit": "g",
        "calories_kcal": 100,
        "protein_g": 5,
        "carbs_g": 10,
        "fat_g": 2,
        "nutrient_basis_qty": 100,
        "nutrient_basis_unit": "g",
        "status": "verified",
    }
    payload.update(overrides)
    response = client.post("/api/foods", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def create_recipe(client, foods):
    response = client.post(
        "/api/recipes",
        json={
            "name": "Recette de test",
            "portions": 2,
            "prep_minutes": 20,
            "instructions": "Instructions de test",
            "source_url": "https://example.org/test-recipe",
            "consulted_on": "2026-12-28",
            "status": "partial",
            "ingredients": [
                {"food_id": foods[0]["id"], "name": foods[0]["name"], "quantity": 200, "unit": "g"},
                {"food_id": foods[1]["id"], "name": foods[1]["name"], "quantity": 100, "unit": "g"},
            ],
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_nutrition_workflow(client):
    response = client.put(
        "/api/profile",
        json={"birth_date": "1990-01-01", "sex": "male", "height_cm": 180, "weight_kg": 80},
    )
    assert response.status_code == 200
    response = client.put(
        "/api/nutrition/settings",
        json={
            "activity_factor": 1.2,
            "goal": "maintain",
            "protein_pct": 25,
            "carbs_pct": 45,
            "fat_pct": 30,
            "weekly_budget_min": 40,
            "weekly_budget_max": 45,
            "auto_deduct_stock": True,
        },
    )
    assert response.status_code == 200, response.text
    assert client.get("/api/nutrition/needs").json()["calories"] == 2100

    rice = create_food(client, "Riz de test", calories_kcal=360, protein_g=8, carbs_g=75, fat_g=3)
    lentils = create_food(client, "Lentilles de test", calories_kcal=350, protein_g=25, carbs_g=60, fat_g=1)
    excluded = create_food(client, "Poulet de test", excluded=True, exclusion_reason="viande")
    recipe = create_recipe(client, [rice, lentils])
    assert recipe["nutrition_complete"] is True

    scaled = client.get(f"/api/recipes/{recipe['id']}?portions=4").json()
    assert scaled["ingredients"][0]["scaled_quantity"] == 400
    assert scaled["nutrition"]["calories_kcal"] == recipe["nutrition"]["calories_kcal"] * 2

    rice_lot = client.post(
        "/api/stocks",
        json={"food_id": rice["id"], "quantity": 1000, "unit": "g", "location": "cupboard"},
    ).json()
    lentil_lot = client.post(
        "/api/stocks",
        json={"food_id": lentils["id"], "quantity": 500, "unit": "g", "location": "cupboard"},
    ).json()
    prepared = client.post(f"/api/recipes/{recipe['id']}/prepare", json={"portions": 1})
    assert prepared.status_code == 200, prepared.text
    lots = client.get("/api/stocks").json()
    assert next(lot for lot in lots if lot["id"] == rice_lot["id"])["quantity"] == 900
    assert next(lot for lot in lots if lot["id"] == lentil_lot["id"])["quantity"] == 450

    response = client.post(f"/api/recipes/{recipe['id']}/prepare", json={"portions": 100})
    assert response.status_code == 409
    lots_after_error = client.get("/api/stocks").json()
    assert next(lot for lot in lots_after_error if lot["id"] == rice_lot["id"])["quantity"] == 900
    history = client.get(f"/api/recipes/{recipe['id']}/history").json()
    assert any(item["action"] == "prepare" for item in history)

    week = "2026-12-28"
    for day, key in [(0, "lunch"), (0, "dinner")]:
        response = client.post(
            f"/api/menu/slots?week_start={week}",
            json={"day_of_week": day, "slot_key": key, "label": key, "time": "12:00" if key == "lunch" else "20:00"},
        )
        assert response.status_code == 201, response.text
    response = client.post("/api/menu/generate", json={"week_start": week, "mode": "automatic"})
    assert response.status_code == 200, response.text
    menu = response.json()
    assert len(menu["slots"]) == 2
    assert all(slot["item"] for slot in menu["slots"])
    slot = menu["slots"][0]
    item_id = slot["item"]["id"]
    for enabled in (False, True):
        response = client.put(
            f"/api/menu/slots/{slot['id']}",
            json={
                "day_of_week": slot["day_of_week"],
                "slot_key": slot["slot_key"],
                "label": slot["label"],
                "time": slot["time"],
                "enabled": enabled,
            },
        )
        assert response.status_code == 200, response.text
        assert response.json()["enabled"] == int(enabled)
        updated = client.get(f"/api/menu?week_start={week}").json()
        updated_slot = next(item for item in updated["slots"] if item["id"] == slot["id"])
        assert updated_slot["enabled"] == int(enabled)
        assert updated_slot["item"]["id"] == item_id

    validated = client.post(f"/api/menu/items/{item_id}/validate")
    assert validated.status_code == 200, validated.text
    assert validated.json()["stock"]["deductions"]
    history = client.get(f"/api/recipes/{recipe['id']}/history").json()
    assert any(item["action"] == "menu_validation" for item in history)

    price = client.post(
        "/api/prices",
        json={
            "food_id": rice["id"],
            "product_name": "Riz format test",
            "format_qty": 1,
            "format_unit": "kg",
            "package_price": 2.5,
            "source_url": "https://example.org/price",
            "consulted_on": "2026-12-28",
            "status": "verified",
        },
    )
    assert price.status_code == 201, price.text
    shopping = client.get(f"/api/shopping?week_start={week}").json()
    assert shopping["items"]
    assert shopping["estimated_spend"] >= 0

    optimized = client.post(
        "/api/batch-sessions/optimize",
        json={"session_date": week, "available_minutes": 60, "recipe_ids": [recipe["id"]]},
    )
    assert optimized.status_code == 200
    assert optimized.json()["recipes"][0]["id"] == recipe["id"]

    incompatible = client.post(
        "/api/recipes",
        json={
            "name": "Recette exclue de test",
            "ingredients": [{"food_id": excluded["id"], "name": excluded["name"], "quantity": 100, "unit": "g"}],
        },
    )
    assert incompatible.status_code == 201
    assert incompatible.json()["excluded"] is True
