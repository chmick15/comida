from datetime import date, time
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates

from .dependencies import get_backup_manager, get_db
from .models import PinIn, SourceIn
from .security import hash_pin, is_loopback, verify_pin

router = APIRouter()
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))


def meta_value(connection, key: str, default=None):
    row = connection.execute("SELECT value FROM app_meta WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


@router.get("/bootstrap")
def bootstrap(connection=Depends(get_db)):
    from .domain import calculate_needs
    from .nutrition.routes import get_nutrition_settings
    from .nutrition.routes import get_profile
    from .sport.routes import get_sport_settings

    profile = get_profile(connection)
    nutrition = get_nutrition_settings(connection)
    sport = get_sport_settings(connection)
    counts = {}
    for key, table in [("recipes", "recipes"), ("foods", "foods"), ("exercises", "exercises"), ("programs", "programs"), ("workouts", "workouts")]:
        counts[key] = connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    return {
        "profile": profile,
        "nutrition_settings": nutrition,
        "sport_settings": sport,
        "needs": calculate_needs(profile, nutrition),
        "counts": counts,
    }


@router.get("/sources")
def list_sources(connection=Depends(get_db)):
    return [dict(row) for row in connection.execute("SELECT * FROM sources ORDER BY kind, name")]


@router.post("/sources", status_code=201)
def create_source(payload: SourceIn, connection=Depends(get_db)):
    try:
        consulted_on = date.fromisoformat(payload.consulted_on).isoformat()
    except ValueError as error:
        raise HTTPException(status_code=422, detail="consulted_on doit être une date ISO") from error
    with connection:
        cursor = connection.execute(
            """
            INSERT INTO sources (kind, name, url, license, author, consulted_on, status, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (payload.kind, payload.name, payload.url, payload.license, payload.author, consulted_on, payload.status, payload.notes),
        )
    return dict(connection.execute("SELECT * FROM sources WHERE id = ?", (cursor.lastrowid,)).fetchone())


@router.get("/meta")
def read_meta(connection=Depends(get_db)):
    return {
        "backup_time": meta_value(connection, "backup_time", "03:00"),
        "backup_retention": int(meta_value(connection, "backup_retention", "14")),
        "lan_enabled": meta_value(connection, "lan_enabled", "0") == "1",
        "lan_pin_configured": bool(meta_value(connection, "lan_pin_hash")),
        "last_restore": meta_value(connection, "last_restore"),
    }


@router.put("/meta/backup")
async def update_backup_settings(request: Request, connection=Depends(get_db)):
    payload = await request.json()
    try:
        backup_time = time.fromisoformat(payload["backup_time"]).strftime("%H:%M")
        retention = int(payload["backup_retention"])
    except (ValueError, KeyError, TypeError) as error:
        raise HTTPException(status_code=422, detail="Horaire ou rétention invalide") from error
    if not 1 <= retention <= 365:
        raise HTTPException(status_code=422, detail="Rétention entre 1 et 365")
    with connection:
        connection.execute("INSERT OR REPLACE INTO app_meta (key, value) VALUES ('backup_time', ?)", (backup_time,))
        connection.execute("INSERT OR REPLACE INTO app_meta (key, value) VALUES ('backup_retention', ?)", (str(retention),))
    return {"backup_time": backup_time, "backup_retention": retention}


@router.put("/meta/lan")
async def update_lan_settings(request: Request, connection=Depends(get_db)):
    payload = await request.json()
    enabled = bool(payload.get("enabled"))
    pin = payload.get("pin")
    if enabled and not meta_value(connection, "lan_pin_hash") and not pin:
        raise HTTPException(status_code=422, detail="Un code d’accès est requis pour activer le réseau local")
    with connection:
        connection.execute("INSERT OR REPLACE INTO app_meta (key, value) VALUES ('lan_enabled', ?)", ("1" if enabled else "0",))
        if pin:
            validated = PinIn(pin=pin)
            connection.execute("INSERT OR REPLACE INTO app_meta (key, value) VALUES ('lan_pin_hash', ?)", (hash_pin(validated.pin),))
    return {"lan_enabled": enabled, "lan_pin_configured": True}


@router.post("/auth/login")
async def login(request: Request, connection=Depends(get_db)):
    payload = await request.json()
    stored = meta_value(connection, "lan_pin_hash")
    if not stored or not verify_pin(str(payload.get("pin", "")), stored):
        raise HTTPException(status_code=401, detail="Code d’accès invalide")
    token = request.app.state.sessions.create()
    response = JSONResponse({"authenticated": True, "csrf_token": token})
    response.set_cookie(
        "comida_session",
        token,
        max_age=request.app.state.sessions.lifetime_seconds,
        httponly=True,
        samesite="strict",
        secure=request.url.scheme == "https",
        path="/",
    )
    return response


@router.post("/auth/logout")
def logout(request: Request):
    request.app.state.sessions.revoke(request.cookies.get("comida_session"))
    response = JSONResponse({"authenticated": False})
    response.delete_cookie("comida_session", path="/")
    return response


@router.get("/auth/status")
def auth_status(request: Request):
    local = is_loopback(request.client.host if request.client else None)
    return {"local": local, "authenticated": local or request.app.state.sessions.valid(request.cookies.get("comida_session"))}


@router.get("/backups")
def list_backups(manager=Depends(get_backup_manager)):
    return manager.list()


@router.post("/backups", status_code=201)
def create_backup(request: Request, manager=Depends(get_backup_manager)):
    connection = request.app.state.db_path
    from .database import connect
    db = connect(connection)
    try:
        retention = int(meta_value(db, "backup_retention", "14"))
    finally:
        db.close()
    try:
        return manager.create(retention)
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error)) from error


@router.get("/backups/{filename}/verify")
def verify_backup(filename: str, manager=Depends(get_backup_manager)):
    try:
        return manager.verify(filename)
    except Exception as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.post("/backups/{filename}/restore")
def restore_backup(filename: str, manager=Depends(get_backup_manager)):
    try:
        manager.restore(filename)
    except Exception as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return {"restored": filename}


@router.get("/files/{file_path:path}")
def read_user_file(file_path: str, request: Request):
    root = (request.app.state.data_dir / "files").resolve()
    path = (root / file_path).resolve()
    if root not in path.parents or not path.is_file():
        raise HTTPException(status_code=404, detail="Fichier introuvable")
    return FileResponse(path)


@router.get("/{full_path:path}", include_in_schema=False)
def spa(full_path: str, request: Request):
    if full_path.startswith("api/") or full_path == "api":
        return JSONResponse({"detail": "Route introuvable"}, status_code=404)
    return HTMLResponse(templates.get_template("index.html").render({"request": request}))
