"""Cameras, running checks and incidents over the API. The networks are replaced by fixed scenes."""

import cv2
import numpy as np
import pytest

from app.ml.scene import Person, Scene
from app.services import live

PICTURE = cv2.imencode(".jpg", np.full((360, 640, 3), 90, np.uint8))[1].tobytes()
NO_HELMET = Scene([Person((0.1, 0.4, 0.2, 0.8), False, True, False)], [])
SAFE = Scene([Person((0.1, 0.4, 0.2, 0.8), True, True, False)], [])


@pytest.fixture
def officer(make_account):
    return make_account("officer@example.com", "officer")


@pytest.fixture
def scene(monkeypatch):
    def show(value: Scene) -> None:
        monkeypatch.setattr(live, "look", lambda picture: value)

    show(NO_HELMET)
    return show


@pytest.fixture
def camera(officer) -> dict:
    return officer.post("/cameras", json={"name": "Loading dock", "distance": 2}).json


def start(account, camera: dict, source: str = "live") -> str:
    answer = account.post("/checks", json={"camera_id": camera["id"], "source": source})
    assert answer.status_code == 201
    return f"/checks/{answer.json['id']}"


def send(account, check: str, seconds: float, data: bytes = PICTURE):
    return account.post(f"{check}/frames?seconds={seconds}", data=data)


def test_cameras_and_roles(user, officer, camera):
    assert user.get("/cameras").json[0]["name"] == "Loading dock"
    page = f"/cameras/{camera['id']}"
    zone = {"name": "Press", "points": [[0, 0], [1, 0], [1, 1]]}
    change = {"name": "Dock 1", "helmet": False, "zones": [zone]}
    assert user.put(page, json=change).status_code == 403
    assert user.post("/cameras", json=change).status_code == 403
    changed = officer.put(page, json=change).json
    assert changed["name"] == "Dock 1" and changed["zones"][0]["points"][1] == [1, 0]
    assert officer.post("/cameras", json={"name": "Dock 1"}).status_code == 409
    wrong = change | {"zones": [{"name": "x", "points": [[0, 0], [2, 0], [1, 1]]}]}
    assert officer.put(page, json=wrong).status_code == 422
    assert user.get(f"{page}/picture").status_code == 404
    assert officer.put(f"{page}/picture", data=PICTURE).status_code == 204
    assert user.get(f"{page}/picture").data[:2] == b"\xff\xd8"
    assert officer.delete(page).status_code == 204
    assert user.get(page).status_code == 404


def test_live_check_makes_one_incident(user, officer, camera, scene):
    check = start(user, camera)
    answers = [send(user, check, i * 0.5).json for i in range(6)]
    assert answers[0]["people"][0]["number"] == 1
    assert answers[0]["risks"][0]["kind"] == "no_helmet"
    assert [len(a["incidents"]) for a in answers] == [0, 0, 0, 1, 0, 0]
    [incident] = user.get("/incidents").json["items"]
    assert incident["camera"]["name"] == "Loading dock"
    assert (incident["x"], incident["y"]) == pytest.approx((0.15, 0.8))
    assert user.get(f"/incidents/{incident['id']}/picture").data[:2] == b"\xff\xd8"
    [message] = officer.get("/notifications").json["items"]
    assert message["title"] == "Risk at Loading dock"

    ended = user.post(f"{check}/stop").json
    assert (ended["frames"], ended["seconds"], ended["most_people"]) == (6, 2.5, 1)
    assert send(user, check, 9).status_code == 404


def test_photo(user, camera, scene):
    assert len(send(user, start(user, camera, "photo"), 0).json["incidents"]) == 1
    scene(SAFE)
    assert send(user, start(user, camera, "photo"), 0).json["incidents"] == []


def test_wrong_pictures(user, admin, camera, scene):
    check = start(user, camera)
    assert send(user, check, 0, b"no picture").status_code == 400
    assert send(user, check, 0, b"").status_code == 400
    assert send(user, check, 3).status_code == 200
    assert send(user, check, 1).status_code == 400  # back in time
    assert send(user, check, -1).status_code == 422
    assert send(admin, check, 4).status_code == 404  # the check of somebody else


def test_close_an_incident(user, officer, camera, scene):
    send(user, start(user, camera, "photo"), 0)
    [incident] = user.get("/incidents?status=open").json["items"]
    page = f"/incidents/{incident['id']}"
    assert officer.post(f"{page}/close").status_code == 400  # nobody wrote what was done
    assert user.put(f"{page}/action", json={"action": "ok"}).status_code == 422
    assert user.put(f"{page}/action", json={"action": "=Gave out a helmet"}).status_code == 200
    assert user.post(f"{page}/close").status_code == 403
    assert officer.post(f"{page}/close").json["closed_at"]
    assert officer.post(f"{page}/close").status_code == 409
    assert user.put(f"{page}/action", json={"action": "Too late"}).status_code == 409
    assert user.get("/incidents?status=open").json["total"] == 0
    assert user.get("/incidents?kind=no_vest").json["total"] == 0
    assert user.get("/incidents/report.csv").status_code == 403
    lines = officer.get("/incidents/report.csv").text.splitlines()
    assert len(lines) == 2 and "'=Gave out a helmet" in lines[1]


def test_dashboard(user, camera, scene):
    empty = user.get("/dashboard").json
    assert empty["open"] == 0 and empty["cameras"][0]["open"] == 0
    send(user, start(user, camera, "photo"), 0)
    totals = user.get("/dashboard").json
    assert totals["open"] == 1 and totals["kinds"] == {"no_helmet": 1}
    assert sum(totals["hours"].values()) == 1 and totals["cameras"][0]["open"] == 1


def test_sign_in_needed(client):
    for path in ("cameras", "incidents", "dashboard", "model-card"):
        assert client.get(f"/api/v1/{path}").status_code == 401
