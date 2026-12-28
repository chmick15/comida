import sqlite3

from app.database import connect, init_db


def test_existing_database_is_migrated_without_data_loss(tmp_path):
    path = tmp_path / "nutrition-sport.sqlite3"
    connection = sqlite3.connect(path)
    connection.execute(
        "CREATE TABLE profile (id INTEGER PRIMARY KEY, first_name TEXT, birth_date TEXT, sex TEXT, height_cm REAL, weight_kg REAL, general_preferences TEXT, updated_at TEXT)"
    )
    connection.execute("INSERT INTO profile (id, first_name) VALUES (1, 'Conservé')")
    connection.execute(
        "CREATE TABLE sport_equipment (id INTEGER PRIMARY KEY, name TEXT, kind TEXT, unit_weight_kg REAL, quantity INTEGER, notes TEXT)"
    )
    connection.commit()
    connection.close()

    init_db(path)
    connection = connect(path)
    profile_columns = {row["name"] for row in connection.execute("PRAGMA table_info(profile)")}
    equipment_columns = {row["name"] for row in connection.execute("PRAGMA table_info(sport_equipment)")}
    settings_columns = {row["name"] for row in connection.execute("PRAGMA table_info(sport_settings)")}
    assert "age_years" in profile_columns
    assert "assembly_kinds" in equipment_columns
    assert "progression_increment_kg" in settings_columns
    assert connection.execute("SELECT first_name FROM profile WHERE id = 1").fetchone()[0] == "Conservé"
    connection.close()
