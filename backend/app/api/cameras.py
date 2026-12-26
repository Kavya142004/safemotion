import uuid
from datetime import datetime
from urllib.parse import urlsplit

from flask import Blueprint, Response, g, jsonify, request
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select

from app.api.deps import login_required, read_body
from app.api.schemas import ApiModel
from app.core.errors import Conflict, Forbidden, NotFound
from app.db.models import Camera
from app.db.session import get_db
from app.services.audit import add_audit_log
from app.services.floor import Floor
from app.services.live import read_picture, to_jpeg
from app.services.streams import streams

bp = Blueprint("cameras", __name__)
HIDDEN = "***"  # shown instead of the password of a network camera


class Zone(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    points: list[tuple[float, float]] = Field(min_length=3, max_length=20)

    @field_validator("points")
    @classmethod
    def inside_the_picture(cls, points):
        if any(not (0 <= value <= 1) for point in points for value in point):
            raise ValueError("Points must be from 0 to 1.")
        return points


class CameraIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    helmet: bool = True
    vest: bool = True
    distance: float = Field(default=3, ge=0, le=15)
    speed: float = Field(default=0, ge=0, le=40)
    floor: Floor | None = None
    address: str | None = Field(default=None, max_length=300)
    zones: list[Zone] = Field(default=[], max_length=10)

    @field_validator("address")
    @classmethod
    def is_a_stream(cls, address):
        if not address:
            return None
        parts = urlsplit(address)
        if parts.scheme not in ("rtsp", "rtsps", "http", "https") or not parts.hostname:
            raise ValueError("Use an address like rtsp://192.168.1.20:554/stream1.")
        return address


def hide_password(address: str | None) -> str | None:
    """rtsp://user:secret@camera -> rtsp://user:***@camera. The password never leaves the server."""
    password = urlsplit(address or "").password
    return address.replace(f":{password}@", f":{HIDDEN}@", 1) if password else address


class CameraOut(ApiModel):
    id: uuid.UUID
    name: str
    helmet: bool
    vest: bool
    distance: float
    speed: float
    floor: Floor | None
    address: str | None
    zones: list[Zone]
    created_at: datetime

    @field_validator("address")
    @classmethod
    def without_password(cls, address):
        return hide_password(address)


def officer_only() -> None:
    if g.user.role == "supervisor":
        raise Forbidden("Only a safety officer can do this.")


def get_camera(camera_id: uuid.UUID) -> Camera:
    camera = get_db().get(Camera, camera_id)
    if camera is None:
        raise NotFound("Camera not found.")
    return camera


def fill(camera: Camera, data: CameraIn) -> None:
    same_name = select(Camera.id).where(Camera.name == data.name)
    if get_db().scalar(same_name) not in (None, camera.id):
        raise Conflict("There is already a camera with this name.")
    if data.address and data.address == hide_password(camera.address):
        data.address = camera.address  # not changed, so the saved password stays
    for name, value in data.model_dump(mode="json").items():
        setattr(camera, name, value)


@bp.get("/cameras")
@login_required
def list_cameras():
    cameras = get_db().scalars(select(Camera).order_by(Camera.name))
    return jsonify([CameraOut.model_validate(c) for c in cameras])


@bp.post("/cameras")
@login_required
def create_camera():
    officer_only()
    db, camera = get_db(), Camera()
    fill(camera, read_body(CameraIn))
    db.add(camera)
    db.flush()
    add_audit_log(db, g.user, "camera.created", str(camera.id), name=camera.name)
    db.commit()
    return jsonify(CameraOut.model_validate(camera)), 201


@bp.get("/cameras/<uuid:camera_id>")
@login_required
def read_camera(camera_id: uuid.UUID):
    return jsonify(CameraOut.model_validate(get_camera(camera_id)))


@bp.put("/cameras/<uuid:camera_id>")
@login_required
def change_camera(camera_id: uuid.UUID):
    officer_only()
    camera = get_camera(camera_id)
    fill(camera, read_body(CameraIn))
    add_audit_log(get_db(), g.user, "camera.changed", str(camera.id), name=camera.name)
    get_db().commit()
    return jsonify(CameraOut.model_validate(camera))


@bp.delete("/cameras/<uuid:camera_id>")
@login_required
def delete_camera(camera_id: uuid.UUID):
    officer_only()
    db, camera = get_db(), get_camera(camera_id)
    add_audit_log(db, g.user, "camera.deleted", str(camera.id), name=camera.name)
    db.delete(camera)
    db.commit()
    return "", 204


@bp.get("/cameras/<uuid:camera_id>/picture")
@login_required
def read_camera_picture(camera_id: uuid.UUID):
    picture = get_camera(camera_id).picture
    if picture is None:
        raise NotFound("This camera has no picture yet.")
    return Response(
        picture, mimetype="image/jpeg", headers={"Cache-Control": "private, max-age=60"}
    )


@bp.put("/cameras/<uuid:camera_id>/picture")
@login_required
def change_camera_picture(camera_id: uuid.UUID):
    """The background for drawing zones. It should show the place without people."""
    officer_only()
    get_camera(camera_id).picture = to_jpeg(read_picture(request.get_data()))
    get_db().commit()
    return "", 204


@bp.get("/cameras/<uuid:camera_id>/live")
@login_required
def read_stream(camera_id: uuid.UUID):
    """The newest picture of a camera that the server watches by itself, faces are hidden."""
    get_camera(camera_id)
    stream = streams.get(camera_id)
    if stream is None:
        raise NotFound("The server does not watch this camera.")
    return stream.as_dict()
