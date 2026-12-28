import json
import sqlite3
from pathlib import Path

from .domain import convert_quantity

SEED_DIR = Path(__file__).parent / "seed"
STATIC_DIR = Path(__file__).parent / "static"
GIF_ATTRIBUTION = "Open Exercise Animations (alejacre), CC0 1.0. Animation non relue par un coach ; guide visuel uniquement."
RECIPE_SOURCES = [
    (
        "recipe_lavender",
        "recipe",
        "Lavender & Macarons — porridge sans lait",
        "https://www.lavenderandmacarons.com/3-minute-healthy-oatmeal-recipe-without-milk/",
        None,
        "Iryna Bychkiv",
        "2026-12-28",
        "partial",
        "Consultation manuelle ; instructions reformulées. Droits de réutilisation non validés pour un import automatique.",
    ),
    (
        "recipe_cestachef",
        "recipe",
        "CestaChef — recettes consultées manuellement",
        "https://www.cestachef.es/",
        None,
        "CestaChef",
        "2026-12-28",
        "partial",
        "Consultation manuelle ; instructions reformulées. Droits de réutilisation non validés pour un import automatique.",
    ),
    (
        "recipe_cookpad",
        "recipe",
        "Cookpad — guiso de lentilles",
        "https://cookpad.com/es/recetas/12513225-guiso-de-lentejas-garbanzos-arroz-y-verduras-vegano",
        None,
        "Pedro Angel Lazarte / Cookpad",
        "2026-12-28",
        "partial",
        "Consultation manuelle ; instructions reformulées. Droits de réutilisation non validés pour un import automatique.",
    ),
]


def _payload(name: str) -> dict:
    return json.loads((SEED_DIR / name).read_text())


def _has_meta(connection: sqlite3.Connection, key: str) -> bool:
    return connection.execute("SELECT 1 FROM app_meta WHERE key = ?", (key,)).fetchone() is not None


def _mark_meta(connection: sqlite3.Connection, key: str) -> None:
    connection.execute("INSERT OR IGNORE INTO app_meta (key, value) VALUES (?, '1')", (key,))


def _ensure_sources(connection: sqlite3.Connection, sources: list[tuple]) -> None:
    connection.executemany(
        """
        INSERT OR IGNORE INTO sources
          (key, kind, name, url, license, author, consulted_on, status, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        sources,
    )


def _ensure_food(connection: sqlite3.Connection, food: dict) -> int | None:
    row = connection.execute("SELECT * FROM foods WHERE name = ?", (food["name"],)).fetchone()
    if row:
        if convert_quantity(1, food["unit"], row["unit"]) is None:
            return None
        return row["id"]
    cursor = connection.execute(
        """
        INSERT INTO foods (name, category, unit, nutrient_basis_qty, nutrient_basis_unit, status, notes)
        VALUES (?, 'recette', ?, 100, ?, 'unverified', ?)
        """,
        (
            food["name"],
            food["unit"],
            food["unit"],
            "Aliment technique issu d’une recette sourcée ; nutriments et prix non renseignés.",
        ),
    )
    return cursor.lastrowid


def _seed_gifs(connection: sqlite3.Connection) -> None:
    payload = _payload("gif_mappings.json")
    source = payload["source"]
    _ensure_sources(
        connection,
        [(
            source["key"],
            "exercise_media",
            source["name"],
            source["url"],
            source["license"],
            source["author"],
            payload["consulted_on"],
            source["status"],
            source["notes"],
        )],
    )
    if _has_meta(connection, "seed_gifs_loaded"):
        return
    complete = True
    for mapping in payload["mappings"]:
        exercise = connection.execute(
            "SELECT id FROM exercises WHERE external_id = ?", (mapping["external_id"],)
        ).fetchone()
        if not exercise:
            complete = False
            continue
        relative = f"media/exercises/{mapping['external_id']}/animation.gif"
        local = STATIC_DIR / relative
        if not local.exists():
            complete = False
            continue
        exists = connection.execute(
            "SELECT 1 FROM exercise_media WHERE exercise_id = ? AND path = ?",
            (exercise["id"], relative),
        ).fetchone()
        if exists:
            continue
        source_url = (
            "https://raw.githubusercontent.com/alejacre/open-exercise-animations/main/media/"
            f"{mapping['animation_id']}.gif"
        )
        connection.execute(
            """
            INSERT INTO exercise_media
              (exercise_id, kind, path, url, license, source_url, attribution, status, frame_order)
            VALUES (?, 'gif', ?, NULL, 'CC0-1.0', ?, ?, 'partial', 100)
            """,
            (exercise["id"], relative, source_url, GIF_ATTRIBUTION),
        )
    if complete:
        _mark_meta(connection, "seed_gifs_loaded")


def _seed_recipes(connection: sqlite3.Connection) -> None:
    _ensure_sources(connection, RECIPE_SOURCES)
    if _has_meta(connection, "seed_recipes_loaded"):
        return
    if connection.execute("SELECT COUNT(*) FROM recipes").fetchone()[0] == 0:
        payload = _payload("recipes.json")
        source_ids = {
            row["key"]: row["id"]
            for row in connection.execute(
                "SELECT id, key FROM sources WHERE key IN ('recipe_lavender', 'recipe_cestachef', 'recipe_cookpad')"
            )
        }
        for item in payload["recipes"]:
            cursor = connection.execute(
                """
                INSERT INTO recipes
                  (name, category, portions, prep_minutes, difficulty, instructions, conservation,
                   substitutions, tips, favorite, source_id, source_url, consulted_on, adaptations, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?, ?)
                """,
                (
                    item["name"],
                    item["category"],
                    item["portions"],
                    item["prep_minutes"],
                    item["difficulty"],
                    item["instructions"],
                    item["conservation"],
                    item["substitutions"],
                    item["tips"],
                    source_ids[item["source_key"]],
                    item["source_url"],
                    item["consulted_on"],
                    item["adaptations"],
                    item["status"],
                ),
            )
            recipe_id = cursor.lastrowid
            for position, ingredient in enumerate(item["ingredients"]):
                food_id = _ensure_food(connection, ingredient["food"]) if ingredient.get("food") else None
                connection.execute(
                    """
                    INSERT INTO recipe_ingredients (recipe_id, food_id, name, quantity, unit, notes, position)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        recipe_id,
                        food_id,
                        ingredient["name"],
                        ingredient["quantity"],
                        ingredient["unit"],
                        ingredient.get("notes"),
                        position,
                    ),
                )
    _mark_meta(connection, "seed_recipes_loaded")


def _dose_for_week(payload: dict, week: int) -> dict:
    for dose in payload["progression"]:
        if week in dose["weeks"]:
            return dose
    raise ValueError(f"Semaine de programme non configurée : {week}")


def _seed_program(connection: sqlite3.Connection) -> None:
    if _has_meta(connection, "seed_starter_program_loaded"):
        return
    if connection.execute("SELECT COUNT(*) FROM programs").fetchone()[0] != 0:
        _mark_meta(connection, "seed_starter_program_loaded")
        return
    payload = _payload("program.json")
    exercise_ids = {}
    for template in payload["day_templates"]:
        for item in template["exercises"]:
            external_id = item["external_id"]
            exercise = connection.execute(
                "SELECT id FROM exercises WHERE external_id = ?", (external_id,)
            ).fetchone()
            if not exercise:
                return
            gif = connection.execute(
                "SELECT 1 FROM exercise_media WHERE exercise_id = ? AND kind = 'gif'",
                (exercise["id"],),
            ).fetchone()
            if not gif:
                return
            exercise_ids[external_id] = exercise["id"]
    with connection:
        cursor = connection.execute(
            """
            INSERT INTO programs (name, organization, weeks, days_per_week, session_minutes, level)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                payload["name"],
                payload["organization"],
                payload["weeks"],
                payload["days_per_week"],
                payload["session_minutes"],
                payload["level"],
            ),
        )
        program_id = cursor.lastrowid
        for week in range(1, payload["weeks"] + 1):
            dose = _dose_for_week(payload, week)
            for day_index, template in enumerate(payload["day_templates"]):
                day_cursor = connection.execute(
                    """
                    INSERT INTO program_days (program_id, week_number, day_index, day_of_week, name, duration_minutes)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        program_id,
                        week,
                        day_index,
                        payload["weekdays"][day_index],
                        template["name"],
                        payload["session_minutes"],
                    ),
                )
                for position, item in enumerate(template["exercises"]):
                    is_plank = item["external_id"] == "Plank"
                    connection.execute(
                        """
                        INSERT INTO program_exercises
                          (day_id, exercise_id, position, sets, reps_min, reps_max, rest_seconds, tempo, load_kg, notes)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            day_cursor.lastrowid,
                            exercise_ids[item["external_id"]],
                            position,
                            dose["sets"],
                            dose["plank_reps_min"] if is_plank else dose["reps_min"],
                            dose["plank_reps_max"] if is_plank else dose["reps_max"],
                            dose["rest_seconds"],
                            "maintien" if is_plank else "2-0-2",
                            item["load_kg"],
                            item["notes"] + " Progression en séries, répétitions ou durée ; aucune charge externe automatique.",
                        ),
                    )
    _mark_meta(connection, "seed_starter_program_loaded")


def seed_content(connection: sqlite3.Connection) -> None:
    _seed_gifs(connection)
    _seed_recipes(connection)
    _seed_program(connection)
