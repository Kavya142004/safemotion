"""Demo data. The incidents are real answers of the networks, made by ml/prepare_demo.py."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.models import Camera, Check, Incident, User

DATA = Path(__file__).parent / "data"
ACCOUNTS = (
    ("supervisor@example.com", "Asha Rao", "supervisor"),
    ("officer@example.com", "Meera Iyer", "officer"),
    ("admin@example.com", "Dev Admin", "admin"),
)
BACKGROUNDS = {"Loading dock": "dock", "Storage hall": "hall", "Building site": "site"}


def read_picture(name: str) -> bytes:
    return (DATA / "pictures" / name).read_bytes()


def run(db: Session, password: str) -> list[str]:
    users = [
        User(email=email, full_name=name, role=role, password_hash=hash_password(password))
        for email, name, role in ACCOUNTS
    ]
    supervisor, officer = users[:2]
    demo = json.loads((DATA / "demo.json").read_text())
    cameras = {
        name: Camera(name=name, picture=read_picture(f"{BACKGROUNDS[name]}.jpg"), **rules)
        for name, rules in demo["cameras"].items()
    }
    db.add_all([*users, *cameras.values()])
    db.flush()

    today = datetime.now(UTC).replace(minute=12, second=0, microsecond=0)
    checks: dict[tuple, Check] = {}  # incidents of one picture belong to the same check
    for entry in demo["incidents"]:
        camera = cameras[entry["camera"]]
        at = (today - timedelta(days=entry["days"])).replace(hour=entry["hour"])
        if at > datetime.now(UTC):
            at -= timedelta(days=1)
        key = camera.id, at
        if key not in checks:
            checks[key] = Check(camera_id=camera.id, user_id=supervisor.id, source="photo", frames=1,
                                created_at=at, ended_at=at)  # fmt: skip
            db.add(checks[key])
            db.flush()
        closed = entry["closed"]
        db.add(
            Incident(
                camera_id=camera.id,
                check_id=checks[key].id,
                picture=read_picture(entry["picture"]),
                created_at=at,
                closed_at=at + timedelta(hours=5) if closed else None,
                closed_by_id=officer.id if closed else None,
                **{k: entry[k] for k in ("kind", "detail", "x", "y", "action")},
            )
        )
    db.commit()
    return [email for email, _, _ in ACCOUNTS]
