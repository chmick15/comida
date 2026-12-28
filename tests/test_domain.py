from datetime import date

from app.domain import calculate_needs, convert_quantity, progression_recommendation, workout_stats


def test_convert_units_only_within_measurement_family():
    assert convert_quantity(1.5, "kg", "g") == 1500
    assert convert_quantity(500, "g", "kg") == 0.5
    assert convert_quantity(1, "l", "ml") == 1000
    assert convert_quantity(100, "g", "ml") is None
    assert convert_quantity(2, "unit", "g") is None


def test_mifflin_st_jeor_and_macros():
    profile = {
        "birth_date": "1990-01-01",
        "sex": "male",
        "height_cm": 180,
        "weight_kg": 80,
    }
    settings = {
        "activity_factor": 1.2,
        "goal": "maintain",
        "calorie_adjustment_pct": None,
        "manual_calories": None,
        "protein_pct": 25,
        "carbs_pct": 45,
        "fat_pct": 30,
        "manual_protein_g": None,
        "manual_carbs_g": None,
        "manual_fat_g": None,
    }
    result = calculate_needs(profile, settings, date(2026, 12, 28))
    assert result["bmr"] == 1750
    assert result["calories"] == 2100
    assert result["protein_g"] == 131.3
    assert result["carbs_g"] == 236.3
    assert result["fat_g"] == 70.0
    assert result["status"] == "estimated"


def test_age_can_be_entered_without_birth_date():
    profile = {"age_years": 33, "sex": "male", "height_cm": 185, "weight_kg": 72}
    settings = {
        "activity_factor": 1.2,
        "goal": "maintain",
        "calorie_adjustment_pct": None,
        "manual_calories": None,
        "protein_pct": 25,
        "carbs_pct": 45,
        "fat_pct": 30,
        "manual_protein_g": None,
        "manual_carbs_g": None,
        "manual_fat_g": None,
    }
    result = calculate_needs(profile, settings, date(2026, 12, 28))
    assert result["bmr"] == 1716
    assert result["calories"] == 2060


def test_needs_are_unavailable_without_required_profile():
    result = calculate_needs({}, {})
    assert result["status"] == "unavailable"
    assert result["calories"] is None
    assert result["missing"]


def test_progression_requires_two_qualifying_sessions():
    qualifying = [
        {"actual_reps": 12, "rpe": 6, "quality": 5},
        {"actual_reps": 12, "rpe": 7, "quality": 4},
    ]
    weak = [{"actual_reps": 8, "rpe": 9, "quality": 2}]
    result = progression_recommendation([qualifying, qualifying], 8, 12, 10, 20, 1)
    assert result["weight_kg"] == 11
    held = progression_recommendation([weak, qualifying], 8, 12, 10, 20, 1)
    assert held["weight_kg"] == 10


def test_workout_stats():
    stats = workout_stats([
        {"actual_reps": 10, "weight_kg": 5, "rpe": 6},
        {"actual_reps": 8, "weight_kg": 5, "rpe": 8},
    ])
    assert stats["sets"] == 2
    assert stats["repetitions"] == 18
    assert stats["volume_kg"] == 90
    assert stats["average_rpe"] == 7
