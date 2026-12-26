"""Checks that are running now. They live in memory, the application is one process.

The browser plays the camera or the video and sends one picture after the other. So a video never
has to be uploaded or saved.
"""

import time
from dataclasses import asdict, dataclass, field
from threading import Lock
from uuid import UUID

import cv2
import numpy as np

from app.core.errors import AppError
from app.db.models import Camera, Check, Incident
from app.ml.scene import Scene, hide_faces, look
from app.services.floor import Floor
from app.services.monitor import Monitor, Result
from app.services.rules import Rules

FORGET_AFTER = 120  # seconds without a picture
MAX_SIDE = 960


@dataclass
class RunningCheck:
    user_id: UUID | None
    monitor: Monitor
    frames: int = 0
    seconds: float = 0
    most_people: int = 0
    used_at: float = field(default_factory=time.monotonic)
    lock: Lock = field(default_factory=Lock)


running: dict[UUID, RunningCheck] = {}


def read_rules(camera: Camera) -> Rules:
    floor = Floor.model_validate(camera.floor) if camera.floor else None
    return Rules(camera.helmet, camera.vest, camera.distance, camera.speed, camera.zones, floor)


def start(check: Check, camera: Camera) -> None:
    forget_old_checks()
    monitor = Monitor(read_rules(camera), photo=check.source == "photo")
    running[check.id] = RunningCheck(check.user_id, monitor)


def forget_old_checks() -> None:
    now = time.monotonic()
    for key in [k for k, c in running.items() if now - c.used_at > FORGET_AFTER]:
        running.pop(key, None)


def read_picture(data: bytes) -> np.ndarray:
    picture = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR) if data else None
    if picture is None or min(picture.shape[:2]) < 100:
        raise AppError("Send a picture as JPG or PNG with at least 100 x 100 pixels.")
    return shrink(picture)


def shrink(picture: np.ndarray) -> np.ndarray:
    scale = min(MAX_SIDE / max(picture.shape[:2]), 1)
    return cv2.resize(picture, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)


def to_jpeg(picture: np.ndarray) -> bytes:
    return cv2.imencode(".jpg", picture, [cv2.IMWRITE_JPEG_QUALITY, 85])[1].tobytes()


def draw(picture: np.ndarray, box) -> np.ndarray:
    height, width = picture.shape[:2]
    left, top, right, bottom = (np.array(box) * [width, height, width, height]).astype(int).tolist()
    return cv2.rectangle(picture, (left, top), (right, bottom), (32, 45, 217), 3)


def describe(scene: Scene, result: Result, floor: Floor | None) -> dict:
    """The answer for the browser."""
    people = [
        asdict(person) | {"number": number, "place": floor and floor.place(*person.feet)}
        for person, number in zip(scene.people, result.numbers, strict=True)
    ]
    forklifts = [
        {"box": box, "speed": speed, "place": floor and floor.place((box[0] + box[2]) / 2, box[3])}
        for box, speed in zip(scene.forklifts, result.speeds, strict=True)
    ]
    risks = [asdict(risk) for risk in result.risks]
    return {"people": people, "forklifts": forklifts, "risks": risks}


def check_picture(
    check: RunningCheck, picture: np.ndarray, seconds: float
) -> tuple[dict, list[Incident]]:
    """The answer for the browser and the new incidents, not saved yet."""
    with check.lock:
        if seconds < check.seconds:
            raise AppError("The pictures are not in the right order.")
        begin = time.perf_counter()
        scene = look(picture)
        shape = picture.shape[1] / picture.shape[0]
        result = check.monitor.step(scene, shape, seconds)
        check.frames += 1
        check.seconds = seconds
        check.most_people = max(check.most_people, len(scene.people))
        check.used_at = time.monotonic()
    private = hide_faces(picture, scene.people) if result.new else picture
    incidents = []
    for risk in result.new:
        box = (
            scene.forklifts[risk.forklift] if risk.person is None else scene.people[risk.person].box
        )
        x, y = (box[0] + box[2]) / 2, box[3]
        shown = to_jpeg(draw(private.copy(), box))
        incidents.append(Incident(kind=risk.kind, detail=risk.detail, x=x, y=y, picture=shown))
    answer = describe(scene, result, check.monitor.rules.floor)
    answer["milliseconds"] = round((time.perf_counter() - begin) * 1000)
    return answer, incidents


def copy_results(source: RunningCheck, target: Check) -> None:
    target.frames, target.seconds = source.frames, round(source.seconds, 1)
    target.most_people = source.most_people
