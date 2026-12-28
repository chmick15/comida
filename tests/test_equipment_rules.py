from test_sport_api import configure_equipment


def test_zero_load_and_incompatible_equipment_are_rejected(client):
    configure_equipment(client)
    exercises = client.get("/api/exercises").json()
    dumbbell = next(exercise for exercise in exercises if exercise["external_id"] == "Dumbbell_Bicep_Curl")
    pull_up = next(exercise for exercise in exercises if exercise["external_id"] == "Pullups")
    workout = client.post("/api/workouts", json={}).json()
    zero = client.post(
        f"/api/workouts/{workout['id']}/sets",
        json={"exercise_id": dumbbell["id"], "set_number": 1, "actual_reps": 10, "weight_kg": 0},
    )
    assert zero.status_code == 409
    bodyweight_pull_up = client.post(
        f"/api/workouts/{workout['id']}/sets",
        json={"exercise_id": pull_up["id"], "set_number": 1, "actual_reps": 5, "weight_kg": 0},
    )
    assert bodyweight_pull_up.status_code == 201, bodyweight_pull_up.text
