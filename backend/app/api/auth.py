from flask import Blueprint, jsonify, request

from app.api.deps import read_body
from app.api.schemas import LoginIn, RegisterIn, SessionOut
from app.core.cache import check_rate_limit
from app.core.config import get_settings
from app.core.errors import Unauthorized
from app.db.session import get_db
from app.services import auth

bp = Blueprint("auth", __name__, url_prefix="/auth")
COOKIE_PATH = "/api/v1/auth"


def send_session(session: dict, status: int = 200):
    """The refresh token goes in a cookie that JavaScript cannot read (HttpOnly) and that
    other websites cannot send (SameSite=Strict). The access token goes in the body."""
    settings = get_settings()
    response = jsonify(SessionOut.model_validate(session))
    response.status_code = status
    response.set_cookie(
        "refresh_token",
        session["refresh_token"],
        max_age=settings.refresh_token_days * 24 * 3600,
        path=COOKIE_PATH,
        httponly=True,
        secure=settings.environment == "production",
        samesite="Strict",
    )
    return response


def limit_attempts() -> None:
    check_rate_limit(f"auth:{request.remote_addr}", get_settings().login_rate_per_minute, 60)


@bp.post("/register")
def register():
    limit_attempts()
    body = read_body(RegisterIn)
    return send_session(auth.register(get_db(), body.email, body.full_name, body.password), 201)


@bp.post("/login")
def login():
    limit_attempts()
    body = read_body(LoginIn)
    return send_session(auth.login(get_db(), body.email, body.password))


@bp.post("/refresh")
def refresh():
    token = request.cookies.get("refresh_token")
    if not token:
        raise Unauthorized("Sign in to continue.")
    return send_session(auth.refresh_session(get_db(), token))


@bp.post("/logout")
def logout():
    if token := request.cookies.get("refresh_token"):
        auth.logout(get_db(), token)
    response = jsonify()
    response.status_code = 204
    response.delete_cookie("refresh_token", path=COOKIE_PATH)
    return response
