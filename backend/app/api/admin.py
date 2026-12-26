import uuid

from flask import Blueprint, g, jsonify, request
from pydantic import BaseModel
from sqlalchemy import or_, select
from sqlalchemy.orm import joinedload

from app.api.deps import login_required, paginate, read_body, search_pattern
from app.api.schemas import AuditOut, UserOut
from app.core.errors import AppError, NotFound
from app.db.models import ROLES, AuditLog, User
from app.db.session import get_db
from app.services.audit import add_audit_log
from app.services.auth import end_all_sessions

bp = Blueprint("admin", __name__, url_prefix="/admin")


class UserAdminIn(BaseModel):
    role: str | None = None
    is_active: bool | None = None


@bp.get("/users")
@login_required(role="admin")
def list_users():
    query = select(User).order_by(User.created_at.desc())
    if text := request.args.get("q"):
        pattern = search_pattern(text)
        query = query.where(or_(User.email.ilike(pattern), User.full_name.ilike(pattern)))
    if role := request.args.get("role"):
        query = query.where(User.role == role)
    return paginate(query, UserOut)


@bp.patch("/users/<uuid:user_id>")
@login_required(role="admin")
def update_user(user_id: uuid.UUID):
    db, body = get_db(), read_body(UserAdminIn)
    if user_id == g.user.id:
        raise AppError("You cannot change your own role or status.")
    user = db.get(User, user_id)
    if user is None:
        raise NotFound("User not found.")
    if body.role and body.role not in ROLES:
        raise AppError("Unknown role.")
    changes = body.model_dump(exclude_none=True)
    for field, value in changes.items():
        setattr(user, field, value)
    if body.is_active is False:
        end_all_sessions(db, user)
    add_audit_log(db, g.user, "user.updated", user.email, **changes)
    db.commit()
    return jsonify(UserOut.model_validate(user))


@bp.get("/audit")
@login_required(role="admin")
def list_audit():
    query = (
        select(AuditLog)
        .options(joinedload(AuditLog.actor))
        .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
    )
    if text := request.args.get("q"):
        pattern = search_pattern(text)
        query = query.where(or_(AuditLog.action.ilike(pattern), AuditLog.target.ilike(pattern)))
    return paginate(query, AuditOut)
