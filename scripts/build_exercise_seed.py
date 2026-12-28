import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEED_DIR = ROOT / "app" / "seed"
MEDIA_DIR = ROOT / "app" / "static" / "media" / "exercises"
CONSULTED_ON = "2026-12-28"
TEXT_URL = "https://raw.githubusercontent.com/yuhonas/free-exercise-db/main/dist/exercises.json"
TEXT_LICENSE_URL = "https://raw.githubusercontent.com/yuhonas/free-exercise-db/main/LICENSE"
TEXT_README_URL = "https://raw.githubusercontent.com/yuhonas/free-exercise-db/main/README.md"
MEDIA_URL = "https://raw.githubusercontent.com/hitmanrepo/open-exercise-illustrations/main/exercises.json"
MEDIA_LICENSE_URL = "https://raw.githubusercontent.com/hitmanrepo/open-exercise-illustrations/main/LICENSE"
MEDIA_RAW = "https://raw.githubusercontent.com/hitmanrepo/open-exercise-illustrations/main/"
SELECTED = [
    ("Bodyweight_Squat", "bodyweight-squat"),
    ("Pushups", "push-up"),
    ("Plank", "plank"),
    ("Dead_Bug", "dead-bug"),
    ("Single_Leg_Glute_Bridge", "single-leg-glute-bridge"),
    ("Crunches", "crunches"),
    ("Reverse_Crunch", "reverse-crunch"),
    ("Dumbbell_Lunges", "dumbbell-lunge"),
    ("Dumbbell_Floor_Press", "dumbbell-floor-press"),
    ("Dumbbell_Bicep_Curl", "biceps-curl"),
    ("Side_Lateral_Raise", "lateral-raises"),
    ("Dumbbell_Shoulder_Press", None),
    ("One-Arm_Dumbbell_Row", None),
    ("Bent_Over_Two-Dumbbell_Row", None),
    ("Romanian_Deadlift", "romanian-deadlift"),
    ("Bent_Over_Barbell_Row", "bent-over-row"),
    ("Barbell_Shoulder_Press", "overhead-press"),
    ("Goblet_Squat", "goblet-squat"),
    ("One-Arm_Kettlebell_Swings", "kettlebell-swing"),
    ("Pullups", "pull-up"),
    ("Chin-Up", "chin-up"),
    ("Farmers_Walk", "farmers-walk"),
    ("Bodyweight_Walking_Lunge", None),
    ("Butt_Lift_Bridge", None),
]


def fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "comida-seed-builder"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


def equipment_from_text(value: str) -> str:
    return {
        "body only": "bodyweight",
        "dumbbell": "dumbbell",
        "kettlebells": "kettlebell",
        "barbell": "barbell",
    }.get(value, "bodyweight")


def main() -> None:
    text_license = fetch(TEXT_LICENSE_URL).decode()
    text_readme = fetch(TEXT_README_URL).decode()
    media_license = fetch(MEDIA_LICENSE_URL).decode()
    if "unencumbered software released into the public domain" not in text_license:
        raise RuntimeError("Licence texte inattendue")
    if "Do not assume they are public domain" not in text_readme:
        raise RuntimeError("Avertissement images absent")
    if "CC0 1.0 Universal" not in media_license:
        raise RuntimeError("Licence média inattendue")
    text_exercises = {item["id"]: item for item in json.loads(fetch(TEXT_URL))}
    media_exercises = {item["id"]: item for item in json.loads(fetch(MEDIA_URL))["exercises"]}
    output = []
    for text_id, media_id in SELECTED:
        text = text_exercises[text_id]
        media = media_exercises.get(media_id) if media_id else None
        equipment = ",".join(media["equipment"]) if media and media.get("equipment") else equipment_from_text(text["equipment"])
        source_level = media.get("level") if media else text.get("level")
        item = {
            "external_id": text_id,
            "name": text["name"],
            "force": text.get("force"),
            "level": "advanced" if source_level == "expert" else source_level,
            "mechanic": text.get("mechanic"),
            "equipment": equipment,
            "primary_muscles": text.get("primaryMuscles", []),
            "secondary_muscles": text.get("secondaryMuscles", []),
            "instructions": text.get("instructions", []),
            "common_errors": [],
            "easier_variants": [],
            "harder_variants": [],
            "category": text.get("category"),
            "tempo": None,
            "rest_seconds": None,
            "source_key": "exercise_text",
            "status": "partial",
            "media": [],
        }
        if media:
            target_dir = MEDIA_DIR / text_id
            target_dir.mkdir(parents=True, exist_ok=True)
            for frame in media.get("frames", []):
                relative = media["images"][frame]
                target = target_dir / f"{frame}.webp"
                target.write_bytes(fetch(MEDIA_RAW + relative))
                item["media"].append({
                    "kind": "image",
                    "path": f"media/exercises/{text_id}/{frame}.webp",
                    "frame_order": len(item["media"]),
                    "license": "CC0-1.0",
                    "source_url": MEDIA_RAW + relative,
                    "attribution": "Open Exercise Illustrations, CC0 1.0. Illustrations générées par IA, non relues par un coach.",
                    "status": "partial",
                })
        output.append(item)
    SEED_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "consulted_on": CONSULTED_ON,
        "text_source": "https://github.com/yuhonas/free-exercise-db",
        "text_license": "Unlicense",
        "media_source": "https://github.com/hitmanrepo/open-exercise-illustrations",
        "media_license": "CC0-1.0",
        "exercises": output,
    }
    (SEED_DIR / "exercises.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    print(f"{len(output)} exercices, {sum(len(item['media']) for item in output)} médias")


if __name__ == "__main__":
    main()
