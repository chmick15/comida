def configure_equipment(client):
    settings = client.put(
        "/api/sport/settings",
        json={
            "level": "beginner",
            "days_per_week": 3,
            "session_minutes": 45,
            "program_weeks": 12,
            "organization": "full_body",
            "total_kit_kg": 20,
            "progression_increment_kg": 1,
        },
    )
    assert settings.status_code == 200, settings.text
    rows = [
        {"name": "Barre de test", "kind": "barbell", "unit_weight_kg": 5, "quantity": 1},
        {"name": "Haltères de test", "kind": "dumbbell", "unit_weight_kg": 2.5, "quantity": 2},
        {"name": "Disques de test", "kind": "plate", "unit_weight_kg": 2.5, "quantity": 4},
        {"name": "Barre de traction de test", "kind": "pull-up-bar", "unit_weight_kg": 0, "quantity": 1},
    ]
    for row in rows:
        response = client.post("/api/equipment", json=row)
        assert response.status_code == 201, response.text
    summary = client.get("/api/equipment").json()["summary"]
    assert summary["recorded_total_kg"] == 20


def test_sport_workflow(client):
    exercises = client.get("/api/exercises").json()
    assert len(exercises) == 24
    assert sum(len(exercise["media"]) for exercise in exercises) == 45
    configure_equipment(client)
    response = client.post(
        "/api/programs",
        json={
            "name": "Programme de test",
            "organization": "full_body",
            "weeks": 12,
            "days_per_week": 3,
            "session_minutes": 45,
            "level": "beginner",
        },
    )
    assert response.status_code == 201, response.text
    program_id = response.json()["id"]
    program = client.get(f"/api/programs/{program_id}").json()
    assert len(program["days"]) == 36
    first_day = program["days"][0]
    assert first_day["exercises"]

    workout = client.post("/api/workouts", json={"program_day_id": first_day["id"]}).json()
    exercise = first_day["exercises"][0]
    response = client.post(
        f"/api/workouts/{workout['id']}/sets",
        json={
            "program_exercise_id": exercise["id"],
            "exercise_id": exercise["exercise_id"],
            "set_number": 1,
            "prescribed_reps": exercise["reps_max"],
            "actual_reps": exercise["reps_max"],
            "weight_kg": 0,
            "rpe": 6,
            "quality": 5,
            "rest_seconds": 90,
        },
    )
    assert response.status_code == 201, response.text
    too_heavy = client.post(
        f"/api/workouts/{workout['id']}/sets",
        json={
            "program_exercise_id": exercise["id"],
            "exercise_id": exercise["exercise_id"],
            "set_number": 2,
            "actual_reps": 8,
            "weight_kg": 999,
        },
    )
    assert too_heavy.status_code == 409
    assert client.post(f"/api/workouts/{workout['id']}/status", json={"status": "finished"}).status_code == 200
    history = client.get("/api/workouts").json()
    assert history[0]["stats"]["sets"] == 1
    progression = client.get(f"/api/progressions/{exercise['exercise_id']}?reps_min=8&reps_max=12")
    assert progression.status_code == 200

    metric = client.post(
        "/api/metrics",
        json={"measured_on": "2026-12-28", "waist_cm": 80, "weight_kg": None},
    )
    assert metric.status_code == 201, metric.text
    photo = client.post(
        f"/api/metrics/{metric.json()['id']}/photo",
        files={"file": ("photo.png", b"\x89PNG\r\n\x1a\n test", "image/png")},
    )
    assert photo.status_code == 201, photo.text
    assert client.get(photo.json()["url"]).status_code == 200
