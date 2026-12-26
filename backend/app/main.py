import logging
import time
import uuid
from datetime import date

from flask import Flask, g, request, send_from_directory
from flask.json.provider import DefaultJSONProvider
from flask_compress import Compress
from pydantic import BaseModel
from sqlalchemy import text

from app.api import account, admin, auth, cameras, checks, incidents
from app.core.config import get_settings
from app.core.errors import NotFound, register_error_handlers
from app.core.logging import configure_logging
from app.db.session import close_db, get_db
from app.services import streams

logger = logging.getLogger("app.access")
MODULES = (auth, account, admin, cameras, checks, incidents)
CONTENT_POLICY = (
    "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
    "font-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; "
    "form-action 'self'"
)


class ApiJson(DefaultJSONProvider):
    """Teaches Flask how to send Pydantic models and dates."""

    sort_keys = False

    @staticmethod
    def default(value):
        if isinstance(value, BaseModel):
            return value.model_dump(mode="json")
        if isinstance(value, date):
            return value.isoformat()
        return DefaultJSONProvider.default(value)


def create_app() -> Flask:
    settings = get_settings()
    configure_logging(settings.log_level)
    app = Flask(__name__, static_folder=None)
    app.json = ApiJson(app)
    app.config["MAX_CONTENT_LENGTH"] = 11 * 1024 * 1024
    Compress(app)
    register_error_handlers(app)
    app.teardown_appcontext(close_db)
    for module in MODULES:
        app.register_blueprint(module.bp, url_prefix=f"/api/v1{module.bp.url_prefix or ''}")

    @app.before_request
    def start_request():
        g.request_id, g.started = uuid.uuid4().hex[:12], time.perf_counter()

    @app.after_request
    def finish_request(response):
        if request.path.startswith("/api/"):
            elapsed = (time.perf_counter() - g.started) * 1000
            logger.info(
                "%s %s %s %.1fms", request.method, request.path, response.status_code, elapsed
            )
        response.headers["X-Request-ID"] = g.request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = CONTENT_POLICY
        if settings.environment == "production":
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        return response

    @app.get("/api/health")
    def health():
        try:
            get_db().execute(text("SELECT 1"))
        except Exception:
            logging.getLogger(__name__).exception("Database health check failed")
            return {"status": "degraded", "database": "unavailable"}, 503
        return {"status": "ok", "database": "ok"}

    if settings.static_dir:
        serve_frontend(app, settings.static_dir.resolve())
    if settings.watch_cameras:
        streams.start()
    return app


def serve_frontend(app: Flask, folder) -> None:
    """Flask also sends the built React app. Unknown paths get index.html for React Router."""

    @app.get("/", defaults={"path": "index.html"})
    @app.get("/<path:path>")
    def frontend(path: str):
        if path.startswith("api/"):
            raise NotFound("Not found.")
        if not (folder / path).is_file():
            path = "index.html"
        response = send_from_directory(folder, path)
        # Vite puts a hash in the asset names, so browsers can keep them forever.
        is_asset = path.startswith("assets/")
        response.headers["Cache-Control"] = (
            "public, max-age=31536000, immutable" if is_asset else "no-cache"
        )
        return response
