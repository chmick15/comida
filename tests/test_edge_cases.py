from datetime import date, timedelta

from app.domain import generate_menu


def test_menu_prefers_budget_and_expiring_stock():
    slots = [{"id": 1, "enabled": 1, "day_of_week": 0, "time": "12:00"}]
    recipes = [
        {
            "id": 1,
            "name": "Chère",
            "excluded": False,
            "favorite": False,
            "nutrition_complete": True,
            "estimated_cost": 20,
            "cost_complete": True,
            "ingredients": [{"food_id": 1, "scaled_quantity": 100, "unit": "g"}],
        },
        {
            "id": 2,
            "name": "Économique",
            "excluded": False,
            "favorite": False,
            "nutrition_complete": True,
            "estimated_cost": 5,
            "cost_complete": True,
            "ingredients": [{"food_id": 2, "scaled_quantity": 100, "unit": "g"}],
        },
    ]
    selected = generate_menu(slots, recipes, "automatic", "2026-12-28", budget_max=6)
    assert selected[0]["recipe_id"] == 2


def test_menu_prioritizes_expiring_ingredients():
    slots = [{"id": 1, "enabled": 1, "day_of_week": 0, "time": "12:00"}]
    recipes = [
        {
            "id": 1,
            "name": "Sans stock",
            "excluded": False,
            "favorite": False,
            "nutrition_complete": True,
            "estimated_cost": None,
            "cost_complete": False,
            "ingredients": [{"food_id": 1, "scaled_quantity": 100, "unit": "g"}],
        },
        {
            "id": 2,
            "name": "À consommer",
            "excluded": False,
            "favorite": False,
            "nutrition_complete": True,
            "estimated_cost": None,
            "cost_complete": False,
            "ingredients": [{"food_id": 2, "scaled_quantity": 100, "unit": "g"}],
        },
    ]
    lots = [{"food_id": 2, "quantity": 100, "unit": "g", "expiry_date": "2026-12-30"}]
    selected = generate_menu(slots, recipes, "automatic", "2026-12-28", lots=lots)
    assert selected[0]["recipe_id"] == 2


def test_invalid_urls_and_units_are_rejected(client):
    response = client.post(
        "/api/sources",
        json={"kind": "recipe", "name": "Mauvaise URL", "url": "javascript:alert(1)", "consulted_on": "2026-12-28", "status": "unverified"},
    )
    assert response.status_code == 422
    food = client.post(
        "/api/foods",
        json={"name": "Aliment unités", "unit": "unit", "status": "unverified"},
    ).json()
    response = client.post(
        "/api/stocks",
        json={"food_id": food["id"], "quantity": 2, "unit": "g", "location": "cupboard"},
    )
    assert response.status_code == 422


def test_expired_lot_is_not_deducted(client):
    food = client.post(
        "/api/foods",
        json={"name": "Aliment périmé", "unit": "g", "calories_kcal": 100, "protein_g": 1, "carbs_g": 1, "fat_g": 1, "status": "verified"},
    ).json()
    recipe = client.post(
        "/api/recipes",
        json={"name": "Recette périmée", "ingredients": [{"food_id": food["id"], "name": food["name"], "quantity": 100, "unit": "g"}]},
    ).json()
    lot = client.post(
        "/api/stocks",
        json={"food_id": food["id"], "quantity": 500, "unit": "g", "location": "fridge", "expiry_date": (date.today() - timedelta(days=1)).isoformat()},
    ).json()
    response = client.post(f"/api/recipes/{recipe['id']}/prepare", json={"portions": 1})
    assert response.status_code == 409
    lots = client.get("/api/stocks").json()
    assert next(item for item in lots if item["id"] == lot["id"])["quantity"] == 500


def test_upper_lower_requires_four_days(client):
    response = client.post(
        "/api/programs",
        json={"name": "Upper/Lower invalide", "organization": "upper_lower", "weeks": 12, "days_per_week": 3, "session_minutes": 45},
    )
    assert response.status_code == 422


def test_stock_value_and_unit_prices(client):
    food = client.post("/api/foods", json={"name": "Valeur", "unit": "g", "status": "verified"}).json()
    lot = client.post(
        "/api/stocks",
        json={"food_id": food["id"], "quantity": 1000, "unit": "g", "location": "cupboard", "purchase_price": 5},
    ).json()
    client.post(f"/api/stocks/{lot['id']}/movements", json={"movement_type": "consumption", "quantity_delta": -200})
    stored = next(item for item in client.get("/api/stocks").json() if item["id"] == lot["id"])
    assert stored["estimated_value"] == 4
    price = client.post(
        "/api/prices",
        json={"food_id": food["id"], "product_name": "Format", "format_qty": 1, "format_unit": "kg", "package_price": 5, "source_url": "https://example.org/price", "consulted_on": "2026-12-28", "status": "verified"},
    )
    assert price.status_code == 201
    assert client.get("/api/prices").json()[0]["price_per_kg_or_l"] == 5


def test_modular_disc_kit_uses_known_disc_weight(client):
    client.put("/api/sport/settings", json={"total_kit_kg": 20})
    for weight in (1.25, 1.5, 2):
        response = client.post(
            "/api/equipment",
            json={
                "name": f"Disques {weight} kg",
                "kind": "plate",
                "unit_weight_kg": weight,
                "quantity": 4,
                "assembly_kinds": ["barbell", "dumbbell", "kettlebell"],
            },
        )
        assert response.status_code == 201, response.text
    summary = client.get("/api/equipment").json()["summary"]
    assert summary["recorded_total_kg"] == 19
    assert summary["max_load_by_kind"]["dumbbell"] == 19
    exercises = client.get("/api/exercises").json()
    dumbbell = next(exercise for exercise in exercises if exercise["external_id"] == "Dumbbell_Bicep_Curl")
    workout = client.post("/api/workouts", json={}).json()
    allowed = client.post(
        f"/api/workouts/{workout['id']}/sets",
        json={"exercise_id": dumbbell["id"], "set_number": 1, "actual_reps": 10, "weight_kg": 19},
    )
    assert allowed.status_code == 201, allowed.text
    refused = client.post(
        f"/api/workouts/{workout['id']}/sets",
        json={"exercise_id": dumbbell["id"], "set_number": 2, "actual_reps": 10, "weight_kg": 19.5},
    )
    assert refused.status_code == 409


def test_equipment_total_cannot_exceed_declared_kit(client):
    client.put("/api/sport/settings", json={"total_kit_kg": 20})
    response = client.post("/api/equipment", json={"name": "Trop", "kind": "dumbbell", "unit_weight_kg": 21, "quantity": 1})
    assert response.status_code == 409


def test_spa_and_security_headers(client):
    for path in ("/", "/nutrition", "/sport/session"):
        response = client.get(path)
        assert response.status_code == 200
        assert response.headers["X-Frame-Options"] == "DENY"
        assert "default-src 'self'" in response.headers["Content-Security-Policy"]


def test_backup_retention(client):
    assert client.put("/api/meta/backup", json={"backup_time": "03:00", "backup_retention": 2}).status_code == 200
    for _ in range(3):
        assert client.post("/api/backups").status_code == 201
    backups = client.get("/api/backups").json()
    assert len(backups) == 2
    assert all(item["status"] == "verified" for item in backups)
