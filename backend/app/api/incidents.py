import csv
import io
import uuid
from datetime import UTC, datetime
from typing import Literal

from flask import Blueprint, Response, g, jsonify
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.api.cameras import officer_only
from app.api.deps import login_required, paginate, read_body, read_query
from app.api.schemas import ApiModel
from app.core.errors import AppError, Conflict, NotFound
from app.db.models import KINDS, Incident
from app.db.session import get_db
from app.services.audit import add_audit_log

bp = Blueprint("incidents", __name__)


class CameraName(ApiModel):
    id: uuid.UUID
    name: str


class IncidentOut(ApiModel):
    id: uuid.UUID
    camera: CameraName
    kind: str
    detail: str
    x: float
    y: float
    action: str | None
    closed_at: datetime | None
    created_at: datetime


class IncidentFilter(BaseModel):
    status: Literal["open", "closed"] | None = None
    kind: Literal[KINDS] | None = None
    camera_id: uuid.UUID | None = None


class ActionIn(BaseModel):
    action: str = Field(min_length=5, max_length=500)


def choose(filters: IncidentFilter):
    query = select(Incident).order_by(Incident.created_at.desc())
    if filters.status:
        is_open = Incident.closed_at.is_(None)
        query = query.where(is_open if filters.status == "open" else ~is_open)
    if filters.kind:
        query = query.where(Incident.kind == filters.kind)
    if filters.camera_id:
        query = query.where(Incident.camera_id == filters.camera_id)
    return query


def get_incident(incident_id: uuid.UUID) -> Incident:
    incident = get_db().get(Incident, incident_id)
    if incident is None:
        raise NotFound("Incident not found.")
    return incident


@bp.get("/incidents")
@login_required
def list_incidents():
    return paginate(choose(read_query(IncidentFilter)), IncidentOut)


@bp.get("/incidents/report.csv")
@login_required
def download_report():
    officer_only()
    file = io.StringIO()
    writer = csv.writer(file)
    writer.writerow(["time_utc", "camera", "risk", "detail", "action", "closed_utc"])
    for i in get_db().scalars(choose(read_query(IncidentFilter)).limit(5000)):
        # A text that starts with = could run as a formula in Excel
        action = f"'{i.action}" if (i.action or "").startswith(("=", "+", "-", "@")) else i.action
        writer.writerow([i.created_at.isoformat(timespec="seconds"), i.camera.name, i.kind, i.detail,
                         action or "", i.closed_at.isoformat(timespec="seconds") if i.closed_at else ""])  # fmt: skip
    return Response(file.getvalue(), mimetype="text/csv")


@bp.get("/incidents/<uuid:incident_id>")
@login_required
def read_incident(incident_id: uuid.UUID):
    return jsonify(IncidentOut.model_validate(get_incident(incident_id)))


@bp.get("/incidents/<uuid:incident_id>/picture")
@login_required
def read_incident_picture(incident_id: uuid.UUID):
    picture = get_incident(incident_id).picture
    return Response(
        picture, mimetype="image/jpeg", headers={"Cache-Control": "private, max-age=3600"}
    )


@bp.put("/incidents/<uuid:incident_id>/action")
@login_required
def write_action(incident_id: uuid.UUID):
    """A supervisor writes what was done. This does not close the incident."""
    incident = get_incident(incident_id)
    if incident.closed_at is not None:
        raise Conflict("This incident is already closed.")
    incident.action = read_body(ActionIn).action
    add_audit_log(get_db(), g.user, "incident.action", str(incident.id))
    get_db().commit()
    return jsonify(IncidentOut.model_validate(incident))


@bp.post("/incidents/<uuid:incident_id>/close")
@login_required
def close_incident(incident_id: uuid.UUID):
    """Only an officer closes an incident, and only when it says what was done."""
    officer_only()
    incident = get_incident(incident_id)
    if incident.closed_at is not None:
        raise Conflict("This incident is already closed.")
    if not incident.action:
        raise AppError("Write down what was done before you close the incident.")
    incident.closed_at, incident.closed_by_id = datetime.now(UTC), g.user.id
    add_audit_log(get_db(), g.user, "incident.closed", str(incident.id))
    get_db().commit()
    return jsonify(IncidentOut.model_validate(incident))
