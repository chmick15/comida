import json
import sqlite3
from pathlib import Path

from .content_seed import seed_content

SCHEMA_PATH = Path(__file__).with_name("schema.sql")
SEED_PATH = Path(__file__).parent / "seed" / "exercises.json"


def connect(path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(path, timeout=10, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 10000")
    return connection


def ensure_column(connection: sqlite3.Connection, table: str, column: str, definition: str) -> None:
    columns = {row["name"] for row in connection.execute(f"PRAGMA table_info({table})")}
    if column not in columns:
        connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def init_db(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = connect(path)
    try:
        connection.execute("PRAGMA journal_mode = WAL")
        connection.executescript(SCHEMA_PATH.read_text())
        ensure_column(connection, "profile", "age_years", "INTEGER")
        ensure_column(connection, "sport_settings", "progression_increment_kg", "REAL")
        ensure_column(connection, "sport_equipment", "assembly_kinds", "TEXT NOT NULL DEFAULT '[]'")
        for column in ("image_url", "image_source_url", "image_license", "image_consulted_on"):
            ensure_column(connection, "foods", column, "TEXT")
        ensure_column(
            connection,
            "foods",
            "image_status",
            "TEXT CHECK (image_status IS NULL OR image_status IN ('verified', 'partial', 'estimated', 'unverified', 'obsolete', 'unavailable'))",
        )
        ensure_column(connection, "recipe_ingredients", "optional", "INTEGER NOT NULL DEFAULT 0")
        ensure_column(connection, "nutrition_settings", "postal_code", "TEXT")
        for column, definition in (
            ("currency", "TEXT NOT NULL DEFAULT 'EUR'"),
            ("postal_code", "TEXT"),
            ("availability", "TEXT NOT NULL DEFAULT 'unknown'"),
            ("promo_price", "REAL"),
            ("valid_from", "TEXT"),
            ("valid_to", "TEXT"),
            ("external_id", "TEXT"),
        ):
            ensure_column(connection, "prices", column, definition)
        connection.execute("INSERT OR IGNORE INTO profile (id) VALUES (1)")
        connection.execute("INSERT OR IGNORE INTO nutrition_settings (id) VALUES (1)")
        connection.execute("INSERT OR IGNORE INTO sport_settings (id) VALUES (1)")
        connection.execute("INSERT OR IGNORE INTO app_meta (key, value) VALUES ('backup_time', '03:00')")
        connection.execute("INSERT OR IGNORE INTO app_meta (key, value) VALUES ('backup_retention', '14')")
        connection.execute("INSERT OR IGNORE INTO app_meta (key, value) VALUES ('lan_enabled', '0')")
        sources = [
            (
                "exercise_text",
                "exercise_text",
                "Free Exercise DB — données JSON",
                "https://github.com/yuhonas/free-exercise-db",
                "Unlicense",
                "yuhonas",
                "2026-12-28",
                "partial",
                "Texte importé. Les images de ce dépôt sont exclues de sa licence et ne sont pas utilisées.",
            ),
            (
                "exercise_media",
                "exercise_media",
                "Open Exercise Illustrations",
                "https://github.com/hitmanrepo/open-exercise-illustrations",
                "CC0-1.0",
                "hitmanrepo",
                "2026-12-28",
                "partial",
                "Illustrations WebP CC0 générées par IA et non relues par un coach. Aucun GIF fourni.",
            ),
            (
                "usda_fdc",
                "nutrients",
                "USDA FoodData Central",
                "https://fdc.nal.usda.gov/",
                "CC0-1.0",
                "U.S. Department of Agriculture",
                "2026-12-28",
                "verified",
                "Seuls des enregistrements FDC identifiables peuvent être importés.",
            ),
            (
                "mifflin_st_jeor",
                "calculation",
                "Mifflin et St Jeor, 1990",
                "https://doi.org/10.1093/ajcn/51.2.241",
                None,
                "Mifflin MD, St Jeor ST",
                "2026-12-28",
                "partial",
                "Équation de prédiction de la dépense au repos, pas une mesure individuelle.",
            ),
        ]
        connection.executemany(
            """
            INSERT OR IGNORE INTO sources
              (key, kind, name, url, license, author, consulted_on, status, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            sources,
        )
        if connection.execute("SELECT COUNT(*) FROM exercises").fetchone()[0] == 0:
            if not connection.execute("SELECT 1 FROM app_meta WHERE key = 'seed_exercises_loaded'").fetchone() and SEED_PATH.exists():
                seed_exercises(connection, json.loads(SEED_PATH.read_text()))
                connection.execute("INSERT INTO app_meta (key, value) VALUES ('seed_exercises_loaded', '1')")
        seed_content(connection)
        connection.commit()
    finally:
        connection.close()


def seed_exercises(connection: sqlite3.Connection, payload: dict) -> None:
    source_ids = {
        row["key"]: row["id"]
        for row in connection.execute("SELECT id, key FROM sources WHERE key IN ('exercise_text', 'exercise_media')")
    }
    for item in payload["exercises"]:
        cursor = connection.execute(
            """
            INSERT INTO exercises
              (external_id, name, force, level, mechanic, equipment, primary_muscles,
               secondary_muscles, instructions, common_errors, easier_variants,
               harder_variants, category, tempo, rest_seconds, source_id, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                item["external_id"],
                item["name"],
                item["force"],
                item["level"],
                item["mechanic"],
                item["equipment"],
                json.dumps(item["primary_muscles"], ensure_ascii=False),
                json.dumps(item["secondary_muscles"], ensure_ascii=False),
                json.dumps(item["instructions"], ensure_ascii=False),
                json.dumps(item["common_errors"], ensure_ascii=False),
                json.dumps(item["easier_variants"], ensure_ascii=False),
                json.dumps(item["harder_variants"], ensure_ascii=False),
                item["category"],
                item["tempo"],
                item["rest_seconds"],
                source_ids.get(item["source_key"]),
                item["status"],
            ),
        )
        for media in item["media"]:
            connection.execute(
                """
                INSERT INTO exercise_media
                  (exercise_id, kind, path, url, license, source_url, attribution, status, frame_order)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    cursor.lastrowid,
                    media["kind"],
                    media["path"],
                    media.get("url"),
                    media["license"],
                    media["source_url"],
                    media["attribution"],
                    media["status"],
                    media["frame_order"],
                ),
            )


def row_dict(row: sqlite3.Row | None) -> dict | None:
    return dict(row) if row is not None else None


def rows_dict(rows: list[sqlite3.Row]) -> list[dict]:
    return [dict(row) for row in rows]
