import uuid
from datetime import UTC, datetime, timedelta
from typing import Literal

from flask import Blueprint, g, jsonify, request
from pydantic import BaseModel, Field
from sqlalchemy import func, select, text

from app.api.cameras import get_camera
from app.api.deps import login_required, read_body, read_query
from app.api.incidents import IncidentOut
from app.api.schemas import ApiModel
from app.core.cache import check_rate_limit
from app.core.errors import NotFound
from app.db.models import Camera, Check, Incident
from app.db.session import get_db
from app.ml.forklifts import load_model_card
from app.services import live
from app.services.incidents import save_incidents

bp = Blueprint("checks", __name__)


class CheckIn(BaseModel):
    camera_id: uuid.UUID
    source: Literal["live", "video", "photo"]


class CheckOut(ApiModel):
    id: uuid.UUID
    camera_id: uuid.UUID
    source: str
    frames: int
    seconds: float
    most_people: int
    created_at: datetime
    ended_at: datetime | None


class FrameQuery(BaseModel):
    seconds: float = Field(ge=0, le=86_400)


@bp.post("/checks")
@login_required
def start_check():
    check_rate_limit(f"check:{g.user.id}", 120, 3600)
    data = read_body(CheckIn)
    camera = get_camera(data.camera_id)
    check = Check(camera_id=camera.id, user_id=g.user.id, source=data.source)
    get_db().add(check)
    get_db().commit()
    live.start(check, camera)
    return jsonify(CheckOut.model_validate(check)), 201


def get_running(check_id: uuid.UUID) -> live.RunningCheck:
    check = live.running.get(check_id)
    if check is None or check.user_id != g.user.id:
        raise NotFound("This check is not running.")
    return check


@bp.post("/checks/<uuid:check_id>/frames")
@login_required
def add_frame(check_id: uuid.UUID):
    """Looks at one picture (JPEG in the body). Only pictures of incidents are saved."""
    db, running = get_db(), get_running(check_id)
    seconds = read_query(FrameQuery).seconds
    answer, incidents = live.check_picture(running, live.read_picture(request.get_data()), seconds)
    save_incidents(db, check_id, incidents, not_to=g.user.id)
    answer["incidents"] = [IncidentOut.model_validate(i).model_dump(mode="json") for i in incidents]
    return answer


@bp.post("/checks/<uuid:check_id>/stop")
@login_required
def stop_check(check_id: uuid.UUID):
    running = get_running(check_id)
    live.running.pop(check_id, None)
    check = get_db().get(Check, check_id)
    live.copy_results(running, check)
    check.ended_at = datetime.now(UTC)
    get_db().commit()
    return jsonify(CheckOut.model_validate(check))


class DashboardQuery(BaseModel):
    minutes: int = Field(default=0, ge=-840, le=840)  # time zone of the browser, India is 330


@bp.get("/dashboard")
@login_required
def dashboard():
    """Totals of the last 30 days, and which camera has most open incidents."""
    db = get_db()
    recent = Incident.created_at >= datetime.now(UTC) - timedelta(days=30)
    is_open = Incident.closed_at.is_(None)
    count = func.count(Incident.id)
    kinds = db.execute(select(Incident.kind, count).where(recent).group_by(Incident.kind))
    minutes = read_query(DashboardQuery).minutes
    local_time = func.timestampadd(text("MINUTE"), minutes, Incident.created_at)
    hour = func.hour(local_time).label("hour")
    hours = db.execute(select(hour, count).where(recent).group_by(hour))
    cameras = db.execute(
        select(Camera.id, Camera.name, count)
        .outerjoin(Incident, (Incident.camera_id == Camera.id) & is_open)
        .group_by(Camera.id, Camera.name)
        .order_by(count.desc(), Camera.name)
    )
    return {
        "open": db.scalar(select(count).where(is_open)),
        "closed": db.scalar(select(count).where(recent, ~is_open)),
        "watched_seconds": float(db.scalar(select(func.sum(Check.seconds))) or 0),
        "kinds": {kind: number for kind, number in kinds},
        "hours": {str(hour): number for hour, number in hours},
        "cameras": [{"id": str(i), "name": name, "open": number} for i, name, number in cameras],
    }


@bp.get("/model-card")
@login_required
def read_model_card():
    return load_model_card()
