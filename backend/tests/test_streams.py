"""Network cameras. A small web server plays the camera, so the real reader is tested."""

import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import cv2
import numpy as np
import pytest
from sqlalchemy import select

from app.db.models import Camera, Check, Incident
from app.ml.scene import Person, Scene
from app.services import live, streams

FLOOR = {"points": [[0.2, 0.9], [0.8, 0.9], [0.65, 0.5], [0.35, 0.5]], "width": 3, "length": 5}


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args) -> None:
        pass


@pytest.fixture
def video(tmp_path):
    """The address of a short video on a web server on this computer."""
    writer = cv2.VideoWriter(
        str(tmp_path / "dock.avi"), cv2.VideoWriter_fourcc(*"MJPG"), 10, (640, 360)
    )
    for i in range(40):
        writer.write(np.full((360, 640, 3), 60 + i, np.uint8))
    writer.release()
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=tmp_path))
    Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/dock.avi"
    server.shutdown()


@pytest.fixture
def officer(make_account):
    return make_account("officer@example.com", "officer")


@pytest.fixture
def someone(monkeypatch):
    monkeypatch.setattr(streams, "PAUSE", 0.0)
    person = Person((0.4, 0.3, 0.5, 0.8), False, True, False)
    monkeypatch.setattr(live, "look", lambda picture: Scene([person], []))


def test_the_server_watches_a_camera(db, user, officer, someone, video, monkeypatch):
    seconds = iter(np.arange(0, 1000, 0.25))
    monkeypatch.setattr(streams.time, "monotonic", lambda: float(next(seconds)))
    camera = officer.post("/cameras", json={"name": "Dock", "address": video, "floor": FLOOR}).json
    saved = db.get(Camera, streams.UUID(camera["id"]))
    stream = streams.streams[saved.id] = streams.Stream()
    streams.read_stream(saved, stream)

    answer = user.get(f"/cameras/{camera['id']}/live").json
    assert answer["state"] == "running" and answer["picture"].startswith("data:image/jpeg")
    assert answer["answer"]["people"][0]["place"] == pytest.approx([1.2, 0.9], abs=0.3)
    check = db.scalar(select(Check))
    assert (check.source, check.frames, check.user_id) == ("stream", 40, None) and check.ended_at
    assert db.scalar(select(Incident.kind)) == "no_helmet"
    assert officer.get("/notifications").json["total"] == 1
    streams.streams.clear()


def test_a_camera_without_connection(db, officer):
    camera = officer.post(
        "/cameras", json={"name": "Dock", "address": "http://127.0.0.1:9/none"}
    ).json
    streams.read_stream(db.get(Camera, streams.UUID(camera["id"])), streams.Stream())
    assert db.scalar(select(Check)) is None  # nothing was seen


def test_cameras_start_and_stop(officer, monkeypatch):
    started = []
    monkeypatch.setattr(streams, "watch", lambda camera, stream: started.append(camera.name))
    body = {"name": "Dock", "address": "rtsp://10.0.0.9/a"}
    page = f"/cameras/{officer.post('/cameras', json=body).json['id']}"
    for _ in range(2):
        streams.update_streams()
    officer.put(page, json=body | {"vest": False})  # new rules
    [old] = streams.streams.values()
    streams.update_streams()
    assert old.stop.is_set()
    officer.put(page, json={"name": "Dock"})
    streams.update_streams()
    assert streams.streams == {} and officer.get(f"{page}/live").status_code == 404
    time.sleep(0.05)
    assert started == ["Dock", "Dock"]


def test_password_of_a_camera_stays_on_the_server(db, officer):
    body = {"name": "Dock", "address": "rtsp://admin:s3cret@10.0.0.9:554/main"}
    camera = officer.post("/cameras", json=body).json
    assert camera["address"] == "rtsp://admin:***@10.0.0.9:554/main"
    officer.put(f"/cameras/{camera['id']}", json=camera | {"name": "Dock 2"})
    saved = db.scalar(select(Camera))
    assert (saved.name, saved.address) == ("Dock 2", body["address"])
    for wrong in ("file:///etc/passwd", "/etc/passwd", "concat:a|b", "rtsp://"):
        assert officer.post("/cameras", json={"name": "X1", "address": wrong}).status_code == 422
