"""Saves new incidents and tells the safety officers."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Camera, Check, Incident, User
from app.services.notifications import notify


def save_incidents(
    db: Session, check_id: UUID, incidents: list[Incident], not_to: UUID | None = None
) -> None:
    """`not_to` is the person who watches right now and sees the incident anyway."""
    if not incidents:
        return
    check = db.get(Check, check_id)
    camera = db.get(Camera, check.camera_id)
    for incident in incidents:
        incident.camera_id, incident.check_id, incident.camera = camera.id, check.id, camera
    db.add_all(incidents)
    names = ", ".join(sorted({i.detail for i in incidents}))
    for user in db.scalars(select(User).where(User.role == "officer")):
        if user.id != not_to:
            notify(db, user, f"Risk at {camera.name}", names, "/app/incidents")
    db.commit()
