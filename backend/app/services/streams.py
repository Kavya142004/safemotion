"""Network cameras that the server watches by itself, day and night, without an open browser.

One thread looks every few seconds into the database which cameras have an address. Each of these
cameras gets its own thread. It reads the stream (RTSP or HTTP) and checks two pictures per second.
"""

import base64
import logging
import os
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from threading import Event, Thread
from uuid import UUID

# Must be set before the first stream is opened. The list stops a stream from opening local files.
os.environ.setdefault(
    "OPENCV_FFMPEG_CAPTURE_OPTIONS",
    "rtsp_transport;tcp|protocol_whitelist;rtsp,rtsps,rtp,srtp,udp,tcp,tls,http,https,crypto",
)

import cv2
from sqlalchemy import select

from app.db.models import Camera, Check
from app.db.session import get_sessionmaker
from app.ml.scene import Person, hide_faces
from app.services import live
from app.services.incidents import save_incidents
from app.services.monitor import Monitor

PAUSE = 0.5  # seconds between two checked pictures
TRY_AGAIN = 5  # seconds after a lost connection
SAVE_EVERY = 60  # seconds between two saves of the totals
WAIT = 5000  # milliseconds for opening a stream or for the next picture
LOOK_FOR_CAMERAS = 5  # seconds
log = logging.getLogger(__name__)


@dataclass
class Stream:
    """What the browser may see of a camera that is watched by the server."""

    state: str = "connecting"  # connecting, running or lost
    at: datetime | None = None  # time of the last picture
    answer: dict | None = None
    picture: str = ""  # JPEG as data URL, faces are hidden
    stop: Event = field(default_factory=Event)
    setup: tuple = ()  # address and rules. After a change the camera starts again.

    def as_dict(self) -> dict:
        at = self.at and self.at.isoformat()
        return {"state": self.state, "at": at, "answer": self.answer, "picture": self.picture}


streams: dict[UUID, Stream] = {}


def start() -> None:
    Thread(target=look_for_cameras, daemon=True, name="cameras").start()


def look_for_cameras() -> None:
    while True:
        try:
            update_streams()
        except Exception:  # for example the database is restarting
            log.exception("Could not read the list of cameras")
        time.sleep(LOOK_FOR_CAMERAS)


def update_streams() -> None:
    """Starts new cameras, stops removed ones, restarts changed ones."""
    with get_sessionmaker()() as db:
        cameras = {c.id: c for c in db.scalars(select(Camera).where(Camera.address.is_not(None)))}
    setups = {
        key: (c.address, c.helmet, c.vest, c.distance, c.speed, str(c.zones), str(c.floor))
        for key, c in cameras.items()
    }
    for key in [k for k, stream in streams.items() if setups.get(k) != stream.setup]:
        streams.pop(key).stop.set()
    for key, camera in cameras.items():
        if key not in streams:
            streams[key] = stream = Stream(setup=setups[key])
            Thread(target=watch, args=(camera, stream), daemon=True, name=camera.name).start()


def watch(camera: Camera, stream: Stream) -> None:
    while not stream.stop.is_set():
        try:
            read_stream(camera, stream)
        except Exception:
            log.exception("Problem with the camera %s", camera.name)
        stream.state = "lost"
        stream.stop.wait(TRY_AGAIN)


def read_stream(camera: Camera, stream: Stream) -> None:
    timeouts = [cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, WAIT, cv2.CAP_PROP_READ_TIMEOUT_MSEC, WAIT]
    capture = cv2.VideoCapture(camera.address, cv2.CAP_FFMPEG, timeouts)
    if not capture.isOpened():
        return
    with get_sessionmaker()() as db:
        check = Check(camera_id=camera.id, source="stream")
        db.add(check)
        db.commit()
        check_id = check.id
    running = live.RunningCheck(None, Monitor(live.read_rules(camera)))
    begin = saved = time.monotonic()
    try:
        # grab() is cheap. It throws old pictures away, so we always check the newest one.
        while not stream.stop.is_set() and capture.grab():
            now = time.monotonic()
            if running.frames and now - begin - running.seconds < PAUSE:
                continue
            _, picture = capture.retrieve()
            check_newest(stream, running, check_id, live.shrink(picture), now - begin)
            if now - saved > SAVE_EVERY:
                save_totals(running, check_id)
                saved = now
    finally:
        capture.release()
        save_totals(running, check_id, ended=True)


def check_newest(stream: Stream, running, check_id: UUID, picture, seconds: float) -> None:
    answer, incidents = live.check_picture(running, picture, seconds)
    if incidents:
        with get_sessionmaker()() as db:
            save_incidents(db, check_id, incidents)
    people = [Person(tuple(p["box"]), None, None, p["driver"]) for p in answer["people"]]
    jpeg = base64.b64encode(live.to_jpeg(hide_faces(picture, people))).decode()
    stream.answer, stream.picture = answer, f"data:image/jpeg;base64,{jpeg}"
    stream.state, stream.at = "running", datetime.now(UTC)


def save_totals(running, check_id: UUID, ended: bool = False) -> None:
    with get_sessionmaker()() as db:
        check = db.get(Check, check_id)
        if check is None:  # the camera was deleted
            return
        live.copy_results(running, check)
        check.ended_at = datetime.now(UTC) if ended else None
        db.commit()
