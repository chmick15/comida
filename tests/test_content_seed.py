import sqlite3

from fastapi.testclient import TestClient

from app.factory import create_app


STARTER_PROGRAM = "Full Body débutant — 12 semaines"


def test_starter_recipes_and_program_have_traceable_content(client):
    recipes = client.get("/api/recipes").json()
    assert len(recipes) == 3
    assert {recipe["category"] for recipe in recipes} == {"petit_dejeuner", "dejeuner"}
    for recipe in recipes:
        assert recipe["source_url"].startswith("https://")
        assert recipe["consulted_on"] == "2026-12-28"
        assert recipe["status"] == "partial"
        assert recipe["excluded"] is False
        assert recipe["nutrition_complete"] is False
        assert all(value is None for value in recipe["nutrition"].values())
        assert recipe["cost_complete"] is False

    programs = client.get("/api/programs").json()
    assert len(programs) == 1
    assert programs[0]["name"] == STARTER_PROGRAM
    assert programs[0]["weeks"] == 12
    assert programs[0]["days"] == 36
    program = client.get(f"/api/programs/{programs[0]['id']}").json()
    assert len(program["days"]) == 36
    for day in program["days"]:
        assert len(day["exercises"]) == 5
        for exercise in day["exercises"]:
            assert any(media["kind"] == "gif" for media in exercise["media"])
            if exercise["equipment"] == "bodyweight":
                assert exercise["load_kg"] == 0
            else:
                assert exercise["load_kg"] is None

    dumbbell_exercise = next(
        exercise
        for day in program["days"][:1]
        for exercise in day["exercises"]
        if exercise["equipment"] != "bodyweight"
    )
    progression = client.get(f"/api/progressions/{dumbbell_exercise['exercise_id']}").json()
    assert progression["weight_kg"] is None
    assert progression["max_load_kg"] is None

    equipment = client.post(
        "/api/equipment",
        json={"name": "Haltères de test", "kind": "dumbbell", "unit_weight_kg": 2.5, "quantity": 2},
    )
    assert equipment.status_code == 201
    initial_progression = client.get(f"/api/progressions/{dumbbell_exercise['exercise_id']}").json()
    assert initial_progression["weight_kg"] is None
    assert initial_progression["max_load_kg"] == 5

    first_week = [day for day in program["days"] if day["week_number"] == 1]
    recovery_week = [day for day in program["days"] if day["week_number"] == 9]
    final_week = [day for day in program["days"] if day["week_number"] == 10]
    assert all(exercise["sets"] == 2 for day in first_week for exercise in day["exercises"])
    assert all(exercise["sets"] == 2 for day in recovery_week for exercise in day["exercises"])
    assert all(exercise["rest_seconds"] == 120 for day in recovery_week for exercise in day["exercises"])
    assert all(
        exercise["reps_min"] == (45 if exercise["tempo"] == "maintien" else 12)
        for day in final_week
        for exercise in day["exercises"]
    )

    gif = next(
        media
        for day in program["days"][:1]
        for exercise in day["exercises"]
        for media in exercise["media"]
        if media["kind"] == "gif"
    )
    assert gif["license"] == "CC0-1.0"
    assert "alejacre/open-exercise-animations" in gif["source_url"]
    assert gif["status"] == "partial"
    response = client.get(f"/static/{gif['path']}")
    assert response.status_code == 200
    assert response.content.startswith((b"GIF87a", b"GIF89a"))


def test_starter_content_is_idempotent_and_preserves_user_data(data_dir):
    with TestClient(create_app(data_dir, start_scheduler=False)) as first:
        assert first.put("/api/profile", json={"first_name": "Utilisateur"}).status_code == 200
        assert first.put(
            "/api/sport/settings",
            json={
                "level": "beginner",
                "days_per_week": 4,
                "session_minutes": 45,
                "program_weeks": 12,
                "organization": "full_body",
                "total_kit_kg": 20,
                "progression_increment_kg": 1.25,
            },
        ).status_code == 200
        custom = first.post(
            "/api/recipes",
            json={"name": "Recette utilisateur", "portions": 1, "ingredients": []},
        )
        assert custom.status_code == 201
        assert first.get("/api/equipment").json()["items"] == []

    with TestClient(create_app(data_dir, start_scheduler=False)) as second:
        assert second.get("/api/profile").json()["first_name"] == "Utilisateur"
        settings = second.get("/api/sport/settings").json()
        assert settings["days_per_week"] == 4
        assert settings["progression_increment_kg"] == 1.25
        assert len(second.get("/api/recipes").json()) == 4
        assert len(second.get("/api/programs").json()) == 1
        assert len(second.get("/api/exercises").json()) == 24
        assert sum(len(item["media"]) for item in second.get("/api/exercises").json()) == 45
        assert second.get("/api/equipment").json()["items"] == []


def test_existing_database_is_upgraded_without_resetting_user_data(data_dir):
    with TestClient(create_app(data_dir, start_scheduler=False)) as first:
        assert first.put("/api/profile", json={"first_name": "Base existante"}).status_code == 200
        response = first.post(
            "/api/equipment",
            json={"name": "Corps", "kind": "bodyweight", "unit_weight_kg": 0, "quantity": 1},
        )
        assert response.status_code == 201

    connection = sqlite3.connect(data_dir / "nutrition-sport.sqlite3")
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("DELETE FROM recipes")
    connection.execute("DELETE FROM programs")
    connection.execute("DELETE FROM exercise_media WHERE kind = 'gif'")
    connection.execute(
        "DELETE FROM app_meta WHERE key IN ('seed_recipes_loaded', 'seed_starter_program_loaded', 'seed_gifs_loaded')"
    )
    connection.commit()
    connection.close()

    with TestClient(create_app(data_dir, start_scheduler=False)) as second:
        assert second.get("/api/profile").json()["first_name"] == "Base existante"
        equipment = second.get("/api/equipment").json()["items"]
        assert [item["name"] for item in equipment] == ["Corps"]
        assert len(second.get("/api/recipes").json()) == 3
        assert len(second.get("/api/programs").json()) == 1
        foods = second.get("/api/foods").json()
        assert len(foods) == len({food["name"] for food in foods})
        assert sum(len(item["media"]) for item in second.get("/api/exercises").json()) == 45
