import json
import sqlite3
import urllib.request

TEXT_URL = "https://raw.githubusercontent.com/yuhonas/free-exercise-db/main/dist/exercises.json"
LICENSE_URL = "https://raw.githubusercontent.com/yuhonas/free-exercise-db/main/LICENSE"
README_URL = "https://raw.githubusercontent.com/yuhonas/free-exercise-db/main/README.md"
ALLOWED = {
    "body only": "bodyweight",
    "dumbbell": "dumbbell",
    "kettlebells": "kettlebell",
    "barbell": "barbell",
}


def fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "comida-exercise-importer"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


def import_text_exercises(connection: sqlite3.Connection) -> dict:
    if b"unencumbered software released into the public domain" not in fetch(LICENSE_URL):
        raise RuntimeError("Licence du texte non validée")
    if b"Do not assume they are public domain" not in fetch(README_URL):
        raise RuntimeError("Avertissement sur les images absent")
    source = connection.execute("SELECT id FROM sources WHERE key = 'exercise_text'").fetchone()
    imported = 0
    skipped = 0
    for item in json.loads(fetch(TEXT_URL)):
        name = item.get("name", "").lower()
        if any(term in name for term in ("bench", "incline", "decline", "seated", "lying", "step up", "step-up")):
            skipped += 1
            continue
        equipment = ALLOWED.get(item.get("equipment"))
        if item["id"] in {"Pullups", "Chin-Up"}:
            equipment = "pull-up-bar"
        if not equipment:
            skipped += 1
            continue
        if connection.execute("SELECT 1 FROM exercises WHERE external_id = ?", (item["id"],)).fetchone():
            continue
        level = "advanced" if item.get("level") == "expert" else item.get("level")
        if level not in {"beginner", "intermediate", "advanced"}:
            level = None
        connection.execute(
            """
            INSERT INTO exercises
              (external_id, name, force, level, mechanic, equipment, primary_muscles,
               secondary_muscles, instructions, common_errors, easier_variants,
               harder_variants, category, tempo, rest_seconds, source_id, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, '[]', '[]', '[]', ?, NULL, NULL, ?, 'partial')
            """,
            (
                item["id"],
                item["name"],
                item.get("force"),
                level,
                item.get("mechanic"),
                equipment,
                json.dumps(item.get("primaryMuscles", []), ensure_ascii=False),
                json.dumps(item.get("secondaryMuscles", []), ensure_ascii=False),
                json.dumps(item.get("instructions", []), ensure_ascii=False),
                item.get("category"),
                source["id"] if source else None,
            ),
        )
        imported += 1
    connection.commit()
    return {"imported": imported, "skipped_incompatible": skipped, "images_imported": 0}
