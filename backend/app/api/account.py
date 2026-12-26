import uuid
from datetime import UTC, datetime

from flask import Blueprint, g, jsonify, request
from sqlalchemy import func, select, update

from app.api.auth import send_session
from app.api.deps import login_required, paginate, read_body
from app.api.schemas import NotificationOut, PasswordIn, ProfileIn, UserOut
from app.core.cache import check_rate_limit
from app.db.models import Notification
from app.db.session import get_db
from app.services import auth

bp = Blueprint("account", __name__)


@bp.get("/me")
@login_required
def read_me():
    return jsonify(UserOut.model_validate(g.user))


@bp.patch("/me")
@login_required
def update_me():
    for field, value in read_body(ProfileIn).model_dump(exclude_none=True).items():
        setattr(g.user, field, value)
    get_db().commit()
    return jsonify(UserOut.model_validate(g.user))


@bp.post("/me/password")
@login_required
def change_password():
    """Changes the password, signs out every other device and starts a new session here."""
    check_rate_limit(f"password:{g.user.id}", 5, 60)
    body = read_body(PasswordIn)
    return send_session(
        auth.change_password(get_db(), g.user, body.current_password, body.new_password)
    )


@bp.get("/notifications")
@login_required
def list_notifications():
    mine = select(Notification).where(Notification.user_id == g.user.id)
    unread = mine.where(Notification.read_at.is_(None))
    query = unread if request.args.get("unread_only") == "true" else mine
    page = paginate(query.order_by(Notification.created_at.desc()), NotificationOut)
    count = get_db().scalar(select(func.count()).select_from(unread.subquery()))
    return page | {"unread": count}


@bp.post("/notifications/read")
@login_required
def mark_read():
    """Marks one notification as read, or all of them when no id is given."""
    query = update(Notification).where(
        Notification.user_id == g.user.id, Notification.read_at.is_(None)
    )
    if chosen := request.args.get("notification_id", type=uuid.UUID):
        query = query.where(Notification.id == chosen)
    get_db().execute(query.values(read_at=datetime.now(UTC)))
    get_db().commit()
    return "", 204
