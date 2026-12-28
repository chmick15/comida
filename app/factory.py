from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from .backups import BackupManager, start_scheduler as start_backup_scheduler
from .config import data_dir_from_env
from .database import init_db
from .nutrition.routes import router as nutrition_router
from .routes import router as common_router, templates
from .security import SessionManager, is_loopback
from .sport.routes import router as sport_router


def create_app(data_dir: Path | None = None, start_scheduler: bool = True) -> FastAPI:
    resolved_data_dir = (data_dir or data_dir_from_env()).resolve()
    resolved_data_dir.mkdir(parents=True, exist_ok=True)
    db_path = resolved_data_dir / "nutrition-sport.sqlite3"
    init_db(db_path)
    app = FastAPI(title="Comida — Nutrition & Sport", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.data_dir = resolved_data_dir
    app.state.db_path = db_path
    app.state.sessions = SessionManager()
    app.state.backup_manager = BackupManager(resolved_data_dir)
    app.mount("/static", StaticFiles(directory=str(Path(__file__).parent / "static")), name="static")
    app.include_router(nutrition_router, prefix="/api")
    app.include_router(sport_router, prefix="/api")
    app.include_router(common_router, prefix="/api")

    @app.get("/", include_in_schema=False)
    def index(request: Request):
        return HTMLResponse(templates.get_template("index.html").render({"request": request}))

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa_root(full_path: str, request: Request):
        if full_path.startswith("api/") or full_path == "api":
            return JSONResponse({"detail": "Route introuvable"}, status_code=404)
        return HTMLResponse(templates.get_template("index.html").render({"request": request}))

    @app.middleware("http")
    async def security_middleware(request: Request, call_next):
        if not is_loopback(request.client.host if request.client else None):
            public_path = request.url.path.startswith("/static") or request.url.path in {"/api/auth/login", "/api/auth/status"}
            enabled = False
            if not public_path:
                from .database import connect
                connection = connect(db_path)
                try:
                    row = connection.execute("SELECT value FROM app_meta WHERE key = 'lan_enabled'").fetchone()
                    enabled = bool(row and row["value"] == "1")
                finally:
                    connection.close()
                if not enabled:
                    if request.url.path.startswith("/api"):
                        return JSONResponse({"detail": "Accès réseau local désactivé"}, status_code=401)
                    return PlainTextResponse("Accès réseau local désactivé", status_code=401)
                token = request.cookies.get("comida_session")
                if request.url.path.startswith("/api"):
                    if not request.app.state.sessions.valid(token):
                        return JSONResponse({"detail": "Authentification réseau local requise"}, status_code=401)
                    if request.method not in {"GET", "HEAD", "OPTIONS"} and request.headers.get("x-csrf-token") != token:
                        return JSONResponse({"detail": "Jeton CSRF requis"}, status_code=403)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; frame-ancestors 'none'"
        return response

    if start_scheduler:
        app.state.backup_thread = start_backup_scheduler(app.state.backup_manager)
    return app
