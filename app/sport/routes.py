import json
import sqlite3
import uuid
from pathlib import PurePosixPath
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile

from ..dependencies import get_db
from ..domain import (
    equipment_summary,
    exercise_load_limit,
    parse_json_fields,
    progression_recommendation,
    workout_stats,
)
from ..importers import import_text_exercises
from ..models import EquipmentIn, ExerciseIn, MetricsIn, ProgramIn, SetIn, SportSettingsIn, WorkoutCreate
from .serializers import exercise_with_media

router = APIRouter()


def require_row(row, message: str = "Enregistrement introuvable") -> dict:
    if row is None:
        raise HTTPException(status_code=404, detail=message)
    return dict(row)


def get_sport_settings(connection: sqlite3.Connection) -> dict:
    return require_row(connection.execute("SELECT * FROM sport_settings WHERE id = 1").fetchone())


def get_equipment_summary(connection: sqlite3.Connection) -> dict:
    settings = get_sport_settings(connection)
    rows = [dict(row) for row in connection.execute("SELECT * FROM sport_equipment")]
    return equipment_summary(rows, settings["total_kit_kg"])


@router.get("/sport/settings")
def read_sport_settings(connection=Depends(get_db)):
    return get_sport_settings(connection)


@router.put("/sport/settings")
def update_sport_settings(payload: SportSettingsIn, connection=Depends(get_db)):
    current = get_equipment_summary(connection)
    if current["recorded_total_kg"] > payload.total_kit_kg:
        raise HTTPException(status_code=409, detail="Le kit déclaré est inférieur au matériel déjà configuré")
    with connection:
        connection.execute(
            """
            UPDATE sport_settings SET level = ?, days_per_week = ?, session_minutes = ?,
              program_weeks = ?, organization = ?, total_kit_kg = ?, progression_increment_kg = ?
            WHERE id = 1
            """,
            (
                payload.level,
                payload.days_per_week,
                payload.session_minutes,
                payload.program_weeks,
                payload.organization,
                payload.total_kit_kg,
                payload.progression_increment_kg,
            ),
        )
    return get_sport_settings(connection)


@router.get("/equipment")
def list_equipment(connection=Depends(get_db)):
    items = []
    for row in connection.execute("SELECT * FROM sport_equipment ORDER BY kind, name"):
        item = dict(row)
        item["assembly_kinds"] = json.loads(item["assembly_kinds"] or "[]")
        items.append(item)
    return {"items": items, "summary": get_equipment_summary(connection)}


@router.post("/equipment", status_code=201)
def create_equipment(payload: EquipmentIn, connection=Depends(get_db)):
    allowed_assemblies = {"barbell", "dumbbell", "kettlebell"}
    if not set(payload.assembly_kinds).issubset(allowed_assemblies):
        raise HTTPException(status_code=422, detail="Type d’assemblage invalide")
    settings = get_sport_settings(connection)
    current = get_equipment_summary(connection)
    added_weight = (payload.unit_weight_kg or 0) * payload.quantity
    if current["recorded_total_kg"] + added_weight > settings["total_kit_kg"]:
        raise HTTPException(status_code=409, detail="Le total du matériel dépasserait le kit déclaré")
    with connection:
        cursor = connection.execute(
            "INSERT INTO sport_equipment (name, kind, unit_weight_kg, quantity, notes, assembly_kinds) VALUES (?, ?, ?, ?, ?, ?)",
            (payload.name, payload.kind, payload.unit_weight_kg, payload.quantity, payload.notes, json.dumps(payload.assembly_kinds)),
        )
    return require_row(connection.execute("SELECT * FROM sport_equipment WHERE id = ?", (cursor.lastrowid,)).fetchone())


@router.delete("/equipment/{equipment_id}", status_code=204)
def delete_equipment(equipment_id: int, connection=Depends(get_db)):
    require_row(connection.execute("SELECT id FROM sport_equipment WHERE id = ?", (equipment_id,)).fetchone())
    with connection:
        connection.execute("DELETE FROM sport_equipment WHERE id = ?", (equipment_id,))
    return None


@router.get("/exercises")
def list_exercises(q: str | None = None, equipment: str | None = None, connection=Depends(get_db)):
    rows = connection.execute("SELECT * FROM exercises ORDER BY name").fetchall()
    result = []
    for row in rows:
        item = exercise_with_media(connection, dict(row))
        if q and q.lower() not in item["name"].lower():
            continue
        if equipment and equipment not in item["equipment"].split(","):
            continue
        result.append(item)
    return result


@router.get("/exercises/{exercise_id}")
def read_exercise(exercise_id: int, connection=Depends(get_db)):
    row = require_row(connection.execute("SELECT * FROM exercises WHERE id = ?", (exercise_id,)).fetchone())
    return exercise_with_media(connection, row)


@router.post("/exercises", status_code=201)
def create_exercise(payload: ExerciseIn, connection=Depends(get_db)):
    with connection:
        cursor = connection.execute(
            """
            INSERT INTO exercises
              (external_id, name, force, level, mechanic, equipment, primary_muscles,
               secondary_muscles, instructions, common_errors, easier_variants,
               harder_variants, category, tempo, rest_seconds, source_id, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.external_id,
                payload.name,
                payload.force,
                payload.level,
                payload.mechanic,
                payload.equipment,
                json.dumps(payload.primary_muscles, ensure_ascii=False),
                json.dumps(payload.secondary_muscles, ensure_ascii=False),
                json.dumps(payload.instructions, ensure_ascii=False),
                json.dumps(payload.common_errors, ensure_ascii=False),
                json.dumps(payload.easier_variants, ensure_ascii=False),
                json.dumps(payload.harder_variants, ensure_ascii=False),
                payload.category,
                payload.tempo,
                payload.rest_seconds,
                payload.source_id,
                payload.status,
            ),
        )
        exercise_id = cursor.lastrowid
    return exercise_with_media(connection, require_row(connection.execute("SELECT * FROM exercises WHERE id = ?", (exercise_id,)).fetchone()))


@router.put("/exercises/{exercise_id}")
def update_exercise(exercise_id: int, payload: ExerciseIn, connection=Depends(get_db)):
    require_row(connection.execute("SELECT id FROM exercises WHERE id = ?", (exercise_id,)).fetchone())
    with connection:
        connection.execute(
            """
            UPDATE exercises SET external_id = ?, name = ?, force = ?, level = ?, mechanic = ?,
              equipment = ?, primary_muscles = ?, secondary_muscles = ?, instructions = ?,
              common_errors = ?, easier_variants = ?, harder_variants = ?, category = ?,
              tempo = ?, rest_seconds = ?, source_id = ?, status = ? WHERE id = ?
            """,
            (
                payload.external_id,
                payload.name,
                payload.force,
                payload.level,
                payload.mechanic,
                payload.equipment,
                json.dumps(payload.primary_muscles, ensure_ascii=False),
                json.dumps(payload.secondary_muscles, ensure_ascii=False),
                json.dumps(payload.instructions, ensure_ascii=False),
                json.dumps(payload.common_errors, ensure_ascii=False),
                json.dumps(payload.easier_variants, ensure_ascii=False),
                json.dumps(payload.harder_variants, ensure_ascii=False),
                payload.category,
                payload.tempo,
                payload.rest_seconds,
                payload.source_id,
                payload.status,
                exercise_id,
            ),
        )
    return exercise_with_media(connection, require_row(connection.execute("SELECT * FROM exercises WHERE id = ?", (exercise_id,)).fetchone()))


@router.post("/exercises/{exercise_id}/media", status_code=201)
async def add_exercise_media(exercise_id: int, request: Request, connection=Depends(get_db)):
    require_row(connection.execute("SELECT id FROM exercises WHERE id = ?", (exercise_id,)).fetchone())
    payload = await request.json()
    kind = payload.get("kind")
    if kind not in {"image", "gif", "video"}:
        raise HTTPException(status_code=422, detail="Type de média invalide")
    path = payload.get("path")
    url = payload.get("url")
    if not path and not url:
        raise HTTPException(status_code=422, detail="Un fichier local ou une URL est requis")
    if not payload.get("license") or not payload.get("source_url"):
        raise HTTPException(status_code=422, detail="La licence et la source sont requises")
    for url_value in (payload.get("url"), payload.get("source_url")):
        if url_value:
            parsed = urlparse(url_value)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise HTTPException(status_code=422, detail="Une URL HTTP ou HTTPS est requise")
    if path:
        media_path = PurePosixPath(path)
        if media_path.is_absolute() or ".." in media_path.parts:
            raise HTTPException(status_code=422, detail="Chemin de média invalide")
    with connection:
        cursor = connection.execute(
            """
            INSERT INTO exercise_media
              (exercise_id, kind, path, url, license, source_url, attribution, status, frame_order)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                exercise_id,
                kind,
                path,
                url,
                payload["license"],
                payload["source_url"],
                payload.get("attribution"),
                payload.get("status", "unverified"),
                payload.get("frame_order", 0),
            ),
        )
    return require_row(connection.execute("SELECT * FROM exercise_media WHERE id = ?", (cursor.lastrowid,)).fetchone())


@router.post("/imports/exercises")
def import_exercises(connection=Depends(get_db)):
    try:
        return import_text_exercises(connection)
    except Exception as error:
        raise HTTPException(status_code=502, detail=str(error)) from error


def eligible_exercises(connection: sqlite3.Connection, level: str | None) -> list[dict]:
    summary = get_equipment_summary(connection)
    allowed_levels = {"beginner"} if level is None else {
        "beginner": {"beginner"},
        "intermediate": {"beginner", "intermediate"},
        "advanced": {"beginner", "intermediate", "advanced"},
    }[level]
    result = []
    for row in connection.execute("SELECT * FROM exercises"):
        exercise = parse_json_fields(dict(row), ["primary_muscles", "secondary_muscles", "instructions"])
        if exercise["level"] not in allowed_levels:
            continue
        if exercise_load_limit(exercise, summary) is None:
            continue
        result.append(exercise)
    return result


def pick_exercise(exercises: list[dict], muscles: set[str], used: set[int], offset: int) -> dict | None:
    aliases = {
        "quads": {"quadriceps"},
        "thighs": {"quadriceps"},
        "back": {"middle back", "back"},
        "lats": {"lats", "latissimus dorsi"},
        "core": {"core", "abdominals"},
    }
    accepted = set(muscles)
    for muscle in muscles:
        accepted.update(aliases.get(muscle, set()))
    candidates = [
        exercise for exercise in exercises
        if exercise["id"] not in used and accepted.intersection(set(exercise["primary_muscles"]))
    ]
    if not candidates:
        return None
    candidates.sort(key=lambda exercise: (exercise["name"].lower(), exercise["id"]))
    return candidates[offset % len(candidates)]


def prescription(exercise: dict) -> dict:
    muscles = set(exercise["primary_muscles"])
    if muscles.intersection({"core", "abdominals", "obliques"}) and exercise.get("mechanic") != "isolation":
        return {"sets": 3, "reps_min": 30, "reps_max": 45, "rest_seconds": exercise["rest_seconds"] or 30, "notes": "Duration en secondes pour les exercices isométriques"}
    if exercise.get("mechanic") == "isolation":
        return {"sets": 3, "reps_min": 10, "reps_max": 15, "rest_seconds": exercise["rest_seconds"] or 60, "notes": None}
    return {"sets": 3, "reps_min": 8, "reps_max": 12, "rest_seconds": exercise["rest_seconds"] or 90, "notes": None}


def create_program(connection: sqlite3.Connection, payload: ProgramIn) -> int:
    if payload.organization == "upper_lower" and payload.days_per_week != 4:
        raise HTTPException(status_code=422, detail="Upper/Lower nécessite 4 séances par semaine")
    settings = get_sport_settings(connection)
    if get_equipment_summary(connection)["exceeds_declared_total"]:
        raise HTTPException(status_code=409, detail="Le matériel configuré dépasse le kit déclaré")
    level = payload.level or settings["level"]
    exercises = eligible_exercises(connection, level)
    if not exercises:
        raise HTTPException(status_code=409, detail="Aucun exercice compatible avec le niveau et le matériel configuré")
    if payload.organization == "full_body":
        patterns = [
            [{"quads", "thighs"}, {"chest", "shoulders"}, {"back", "lats"}, {"hamstrings", "glutes"}, {"core", "abdominals"}, {"forearms", "traps"}],
            [{"hamstrings", "glutes"}, {"back", "lats"}, {"quads", "thighs"}, {"chest", "shoulders"}, {"core", "abdominals"}, {"forearms", "traps"}],
            [{"chest", "shoulders"}, {"quads", "thighs"}, {"back", "lats"}, {"hamstrings", "glutes"}, {"core", "abdominals"}, {"forearms", "traps"}],
            [{"back", "lats"}, {"hamstrings", "glutes"}, {"chest", "shoulders"}, {"quads", "thighs"}, {"core", "abdominals"}, {"forearms", "traps"}],
        ]
        weekdays = {3: [0, 2, 4], 4: [0, 1, 3, 5]}[payload.days_per_week]
        day_names = ["Full Body A", "Full Body B", "Full Body C", "Full Body D"]
    else:
        patterns = [
            [{"chest", "shoulders"}, {"back", "lats"}, {"shoulders"}, {"triceps"}, {"biceps"}],
            [{"quads", "thighs"}, {"glutes"}, {"hamstrings"}, {"core", "abdominals"}],
            [{"back", "lats"}, {"chest"}, {"biceps"}, {"shoulders"}],
            [{"glutes", "hamstrings"}, {"quads", "thighs"}, {"core", "abdominals"}],
        ]
        weekdays = [0, 1, 3, 4]
        day_names = ["Upper A", "Lower A", "Upper B", "Lower B"]
    with connection:
        cursor = connection.execute(
            """
            INSERT INTO programs (name, organization, weeks, days_per_week, session_minutes, level)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (payload.name, payload.organization, payload.weeks, payload.days_per_week, payload.session_minutes, level),
        )
        program_id = cursor.lastrowid
        for week in range(1, payload.weeks + 1):
            for day_index in range(payload.days_per_week):
                day_cursor = connection.execute(
                    """
                    INSERT INTO program_days (program_id, week_number, day_index, day_of_week, name, duration_minutes)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (program_id, week, day_index, weekdays[day_index], day_names[day_index], payload.session_minutes),
                )
                used = set()
                for position, muscle_groups in enumerate(patterns[day_index]):
                    muscles = set().union(*muscle_groups) if isinstance(muscle_groups, list) else muscle_groups
                    exercise = pick_exercise(exercises, muscles, used, day_index + position)
                    if exercise is None:
                        raise HTTPException(status_code=409, detail=f"Exercice introuvable pour {', '.join(sorted(muscles))} avec le matériel configuré")
                    used.add(exercise["id"])
                    dose = prescription(exercise)
                    connection.execute(
                        """
                        INSERT INTO program_exercises
                          (day_id, exercise_id, position, sets, reps_min, reps_max, rest_seconds, tempo, load_kg, notes)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL, ?)
                        """,
                        (
                            day_cursor.lastrowid,
                            exercise["id"],
                            position,
                            dose["sets"],
                            dose["reps_min"],
                            dose["reps_max"],
                            dose["rest_seconds"],
                            exercise.get("tempo"),
                            dose["notes"],
                        ),
                    )
    return program_id


@router.get("/programs")
def list_programs(connection=Depends(get_db)):
    programs = [dict(row) for row in connection.execute("SELECT * FROM programs ORDER BY id DESC")]
    for program in programs:
        program["days"] = connection.execute("SELECT COUNT(*) FROM program_days WHERE program_id = ?", (program["id"],)).fetchone()[0]
    return programs


@router.post("/programs", status_code=201)
def create_program_route(payload: ProgramIn, connection=Depends(get_db)):
    program_id = create_program(connection, payload)
    return require_row(connection.execute("SELECT * FROM programs WHERE id = ?", (program_id,)).fetchone())


@router.get("/programs/{program_id}")
def read_program(program_id: int, connection=Depends(get_db)):
    program = require_row(connection.execute("SELECT * FROM programs WHERE id = ?", (program_id,)).fetchone())
    days = []
    for row in connection.execute("SELECT * FROM program_days WHERE program_id = ? ORDER BY week_number, day_index", (program_id,)):
        day = dict(row)
        day["exercises"] = []
        for exercise_row in connection.execute(
            """
            SELECT pe.*, e.name, e.equipment, e.primary_muscles, e.secondary_muscles, e.instructions
            FROM program_exercises pe JOIN exercises e ON e.id = pe.exercise_id
            WHERE pe.day_id = ? ORDER BY pe.position
            """,
            (day["id"],),
        ):
            item = parse_json_fields(dict(exercise_row), ["primary_muscles", "secondary_muscles", "instructions"])
            item["media"] = [dict(media) for media in connection.execute(
                "SELECT * FROM exercise_media WHERE exercise_id = ? ORDER BY frame_order", (item["exercise_id"],)
            )]
            day["exercises"].append(item)
        days.append(day)
    program["days"] = days
    return program


@router.put("/program-days/{day_id}")
async def update_program_day(day_id: int, request: Request, connection=Depends(get_db)):
    require_row(connection.execute("SELECT id FROM program_days WHERE id = ?", (day_id,)).fetchone())
    payload = await request.json()
    with connection:
        connection.execute(
            "UPDATE program_days SET day_of_week = ?, name = ?, duration_minutes = ? WHERE id = ?",
            (payload["day_of_week"], payload["name"], payload["duration_minutes"], day_id),
        )
    return require_row(connection.execute("SELECT * FROM program_days WHERE id = ?", (day_id,)).fetchone())


@router.post("/workouts", status_code=201)
def create_workout(payload: WorkoutCreate, connection=Depends(get_db)):
    if payload.program_day_id:
        require_row(connection.execute("SELECT id FROM program_days WHERE id = ?", (payload.program_day_id,)).fetchone(), "Jour de programme introuvable")
    with connection:
        cursor = connection.execute(
            "INSERT INTO workouts (program_day_id, notes) VALUES (?, ?)",
            (payload.program_day_id, payload.notes),
        )
    return require_row(connection.execute("SELECT * FROM workouts WHERE id = ?", (cursor.lastrowid,)).fetchone())


@router.get("/workouts")
def list_workouts(connection=Depends(get_db)):
    workouts = []
    for row in connection.execute("SELECT * FROM workouts ORDER BY started_at DESC, id DESC"):
        workout = dict(row)
        sets = [dict(item) for item in connection.execute("SELECT * FROM workout_sets WHERE workout_id = ? ORDER BY set_number, id", (workout["id"],))]
        workout["stats"] = workout_stats(sets)
        workout["sets"] = sets
        workouts.append(workout)
    return workouts


@router.get("/workouts/{workout_id}")
def read_workout(workout_id: int, connection=Depends(get_db)):
    workout = require_row(connection.execute("SELECT * FROM workouts WHERE id = ?", (workout_id,)).fetchone())
    sets = [dict(row) for row in connection.execute("SELECT * FROM workout_sets WHERE workout_id = ? ORDER BY set_number, id", (workout_id,))]
    workout["sets"] = sets
    workout["stats"] = workout_stats(sets)
    if workout["program_day_id"]:
        day = connection.execute("SELECT * FROM program_days WHERE id = ?", (workout["program_day_id"],)).fetchone()
        workout["program_day"] = dict(day) if day else None
        exercises = []
        for row in connection.execute(
            "SELECT * FROM program_exercises WHERE day_id = ? ORDER BY position",
            (workout["program_day_id"],),
        ):
            item = dict(row)
            details = exercise_with_media(
                connection,
                require_row(connection.execute("SELECT * FROM exercises WHERE id = ?", (item["exercise_id"],)).fetchone()),
            )
            for key in ("name", "equipment", "primary_muscles", "secondary_muscles", "instructions", "common_errors", "easier_variants", "harder_variants", "media"):
                item[key] = details[key]
            item["exercise_tempo"] = details["tempo"]
            exercises.append(item)
        workout["exercises"] = exercises
    return workout


@router.post("/workouts/{workout_id}/sets", status_code=201)
def add_workout_set(workout_id: int, payload: SetIn, connection=Depends(get_db)):
    workout = require_row(connection.execute("SELECT * FROM workouts WHERE id = ?", (workout_id,)).fetchone())
    if workout["status"] == "finished":
        raise HTTPException(status_code=409, detail="La séance est terminée")
    exercise = require_row(connection.execute("SELECT * FROM exercises WHERE id = ?", (payload.exercise_id,)).fetchone(), "Exercice introuvable")
    parsed_exercise = parse_json_fields(exercise, ["primary_muscles"])
    required_equipment = {item for item in parsed_exercise["equipment"].split(",") if item and item != "bodyweight"}
    summary = get_equipment_summary(connection)
    limit = exercise_load_limit(parsed_exercise, summary)
    if required_equipment and limit is None:
        raise HTTPException(status_code=409, detail="Matériel incompatible avec cet exercice")
    if required_equipment - {"pull-up-bar"} and payload.weight_kg <= 0:
        raise HTTPException(status_code=409, detail="Une charge externe est requise pour cet exercice")
    if payload.weight_kg > (limit or 0):
        raise HTTPException(status_code=409, detail=f"Charge supérieure au maximum disponible : {limit} kg")
    with connection:
        if workout["status"] == "paused":
            connection.execute("UPDATE workouts SET status = 'active' WHERE id = ?", (workout_id,))
        cursor = connection.execute(
            """
            INSERT INTO workout_sets
              (workout_id, program_exercise_id, exercise_id, set_number, prescribed_reps,
               actual_reps, weight_kg, rpe, quality, rest_seconds)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                workout_id,
                payload.program_exercise_id,
                payload.exercise_id,
                payload.set_number,
                payload.prescribed_reps,
                payload.actual_reps,
                payload.weight_kg,
                payload.rpe,
                payload.quality,
                payload.rest_seconds,
            ),
        )
    return require_row(connection.execute("SELECT * FROM workout_sets WHERE id = ?", (cursor.lastrowid,)).fetchone())


@router.post("/workouts/{workout_id}/status")
async def update_workout_status(workout_id: int, request: Request, connection=Depends(get_db)):
    require_row(connection.execute("SELECT id FROM workouts WHERE id = ?", (workout_id,)).fetchone())
    payload = await request.json()
    status = payload.get("status")
    if status not in {"active", "paused", "finished", "interrupted"}:
        raise HTTPException(status_code=422, detail="Statut invalide")
    with connection:
        connection.execute(
            "UPDATE workouts SET status = ?, finished_at = CASE WHEN ? IN ('finished', 'interrupted') THEN CURRENT_TIMESTAMP ELSE finished_at END WHERE id = ?",
            (status, status, workout_id),
        )
    return require_row(connection.execute("SELECT * FROM workouts WHERE id = ?", (workout_id,)).fetchone())


@router.get("/progressions/{exercise_id}")
def read_progression(exercise_id: int, reps_min: int = Query(default=8, gt=0), reps_max: int = Query(default=12, ge=1), connection=Depends(get_db)):
    exercise = require_row(connection.execute("SELECT * FROM exercises WHERE id = ?", (exercise_id,)).fetchone(), "Exercice introuvable")
    if reps_max < reps_min:
        raise HTTPException(status_code=422, detail="reps_max doit être supérieur ou égal à reps_min")
    workout_ids = [row["workout_id"] for row in connection.execute(
        """
        SELECT ws.workout_id FROM workout_sets ws JOIN workouts w ON w.id = ws.workout_id
        WHERE ws.exercise_id = ? AND w.status = 'finished'
        GROUP BY ws.workout_id ORDER BY MAX(w.finished_at) DESC, ws.workout_id DESC LIMIT 2
        """,
        (exercise_id,),
    )]
    sessions = []
    for workout_id in reversed(workout_ids):
        sessions.append([dict(row) for row in connection.execute(
            "SELECT * FROM workout_sets WHERE workout_id = ? AND exercise_id = ? ORDER BY set_number, id", (workout_id, exercise_id)
        )])
    current_weight = sessions[-1][-1]["weight_kg"] if sessions and sessions[-1] else 0.0
    summary = get_equipment_summary(connection)
    max_load = exercise_load_limit(parse_json_fields(exercise, ["primary_muscles"]), summary)
    required_equipment = {item for item in exercise["equipment"].split(",") if item and item != "bodyweight"}
    if required_equipment and max_load is None:
        return {
            "exercise_id": exercise_id,
            "weight_kg": None,
            "reason": "Matériel non configuré ou charge maximale inconnue ; charge à déterminer",
            "sessions": len(sessions),
            "max_load_kg": None,
        }
    if required_equipment - {"pull-up-bar"} and not sessions:
        return {
            "exercise_id": exercise_id,
            "weight_kg": None,
            "reason": "Charge initiale à déterminer avec le matériel configuré ; aucune charge externe présumée",
            "sessions": 0,
            "max_load_kg": max_load,
        }
    settings = get_sport_settings(connection)
    increment = settings["progression_increment_kg"]
    if increment is None:
        return {"exercise_id": exercise_id, "weight_kg": current_weight, "reason": "Incrément de progression non configuré", "sessions": len(sessions)}
    result = progression_recommendation(sessions, reps_min, reps_max, current_weight, max_load, increment)
    result.update({"exercise_id": exercise_id, "sessions": len(sessions), "max_load_kg": max_load})
    return result


@router.get("/metrics")
def list_metrics(connection=Depends(get_db)):
    metrics = [dict(row) for row in connection.execute("SELECT * FROM body_metrics ORDER BY measured_on DESC, id DESC")]
    for metric in metrics:
        metric["photos"] = [dict(row) for row in connection.execute("SELECT * FROM body_photos WHERE metric_id = ?", (metric["id"],))]
    return metrics


@router.post("/metrics", status_code=201)
def create_metrics(payload: MetricsIn, connection=Depends(get_db)):
    from datetime import date
    try:
        measured_on = date.fromisoformat(payload.measured_on).isoformat()
    except ValueError as error:
        raise HTTPException(status_code=422, detail="measured_on doit être une date ISO") from error
    with connection:
        cursor = connection.execute(
            """
            INSERT INTO body_metrics (measured_on, weight_kg, waist_cm, chest_cm, hips_cm, arm_cm, thigh_cm, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                measured_on,
                payload.weight_kg,
                payload.waist_cm,
                payload.chest_cm,
                payload.hips_cm,
                payload.arm_cm,
                payload.thigh_cm,
                payload.notes,
            ),
        )
    return require_row(connection.execute("SELECT * FROM body_metrics WHERE id = ?", (cursor.lastrowid,)).fetchone())


@router.post("/metrics/{metric_id}/photo", status_code=201)
async def add_metric_photo(metric_id: int, request: Request, file: UploadFile = File(...), connection=Depends(get_db)):
    require_row(connection.execute("SELECT id FROM body_metrics WHERE id = ?", (metric_id,)).fetchone())
    if file.content_type not in {"image/jpeg", "image/png", "image/webp"}:
        raise HTTPException(status_code=422, detail="Format photo non autorisé")
    extension = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}[file.content_type]
    photos_dir = request.app.state.data_dir / "files" / "photos"
    photos_dir.mkdir(parents=True, exist_ok=True)
    path = photos_dir / f"{uuid.uuid4().hex}{extension}"
    size = 0
    with path.open("wb") as handle:
        while chunk := await file.read(1024 * 1024):
            size += len(chunk)
            if size > 10 * 1024 * 1024:
                path.unlink(missing_ok=True)
                raise HTTPException(status_code=413, detail="Photo trop volumineuse")
            handle.write(chunk)
    relative = path.relative_to(request.app.state.data_dir / "files").as_posix()
    with connection:
        cursor = connection.execute(
            "INSERT INTO body_photos (metric_id, path, taken_on) VALUES (?, ?, ?)",
            (metric_id, relative, None),
        )
    return {"id": cursor.lastrowid, "metric_id": metric_id, "path": relative, "url": f"/api/files/{relative}"}
