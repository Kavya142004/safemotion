"""The rules and the memory over time, with scenes that are written by hand."""

import numpy as np
import pytest

from app.ml.boxes import overlap, part_inside, remove_doubles
from app.ml.forklifts import load_model_card
from app.ml.scene import Person, Scene, hide_faces, is_driver
from app.services.monitor import Monitor, Tracker
from app.services.rules import Rules, estimate_distance, find_risks, in_zone

SHAPE = 16 / 9
FORKLIFT = (0.5, 0.3, 0.8, 0.8)


def person(left=0.1, helmet=True, vest=True, driver=False, bottom=0.8) -> Person:
    return Person((left, bottom - 0.4, left + 0.08, bottom), helmet, vest, driver)


def kinds(scene: Scene, **rules) -> list[str]:
    return [r.kind for r in find_risks(scene, Rules(**rules), SHAPE)]


def test_boxes():
    assert overlap((0, 0, 1, 1), (0, 0, 1, 1)) == 1
    assert overlap((0, 0, 0.5, 1), (0.5, 0, 1, 1)) == 0
    assert overlap((0, 0, 0.5, 1), (0.25, 0, 0.75, 1)) == pytest.approx(1 / 3)
    assert part_inside((0.2, 0.2, 0.4, 0.4), (0, 0, 0.3, 1)) == pytest.approx(0.5)
    boxes = np.array([[0, 0, 100, 100], [5, 5, 100, 100], [200, 0, 300, 100]], float)
    assert sorted(remove_doubles(boxes, np.array([0.6, 0.9, 0.5]), 0.5)) == [1, 2]


def test_missing_gear():
    scene = Scene([person(), person(0.3, helmet=False), person(0.6, vest=False)], [])
    assert kinds(scene) == ["no_helmet", "no_vest"]
    assert kinds(scene, helmet=False, vest=False) == []
    assert kinds(Scene([person(helmet=None, vest=None)], [])) == []  # too far away to see


def test_distance_to_a_forklift():
    near, far = person(0.38), person(0.02)
    assert estimate_distance(near, FORKLIFT, SHAPE) == pytest.approx(0.3, abs=0.05)
    assert estimate_distance(far, FORKLIFT, SHAPE) == pytest.approx(3.0, abs=0.1)
    assert kinds(Scene([near, far], [FORKLIFT]), distance=2) == ["near_forklift"]
    assert kinds(Scene([near], [FORKLIFT]), distance=0) == []
    behind = person(0.6, bottom=0.6)  # in the same direction, but further away
    assert estimate_distance(behind, FORKLIFT, SHAPE) > 2


def test_the_driver_is_not_in_danger():
    seat = (0.6, 0.35, 0.7, 0.6)
    assert is_driver(seat, FORKLIFT)
    assert not is_driver((0.6, 0.4, 0.7, 0.82), FORKLIFT)  # stands in front of it
    driver = Person(seat, False, False, True)
    assert kinds(Scene([driver], [FORKLIFT])) == []


def test_zone():
    zone = {"name": "Press", "points": [[0, 0.5], [0.3, 0.5], [0.3, 1], [0, 1]]}
    assert in_zone(person(0.1), zone) and not in_zone(person(0.5), zone)
    assert not in_zone(person(0.1, bottom=0.45), zone)  # only the feet count
    assert kinds(Scene([person(0.1)], []), zones=[zone]) == ["no_entry"]


def test_people_keep_their_numbers():
    tracker = Tracker()
    first = [t.number for t in tracker.follow([(0.1, 0.2, 0.2, 0.8), (0.6, 0.2, 0.7, 0.8)], 0)]
    second = [
        t.number for t in tracker.follow([(0.62, 0.2, 0.72, 0.8), (0.13, 0.2, 0.23, 0.8)], 0.4)
    ]
    assert first == [1, 2] and second == [2, 1]
    assert [t.number for t in tracker.follow([(0.1, 0.2, 0.2, 0.8)], 9)] == [3]  # long gone


def test_a_risk_has_to_last():
    monitor, scene = Monitor(Rules()), Scene([person(helmet=False)], [])
    assert monitor.step(scene, SHAPE, 0).new == []
    assert monitor.step(Scene([person()], []), SHAPE, 0.4).new == []  # one good answer in between
    assert monitor.step(scene, SHAPE, 0.8).new == []
    assert [r.kind for r in monitor.step(scene, SHAPE, 1.6).new] == ["no_helmet"]
    assert monitor.step(scene, SHAPE, 2.0).new == []  # reported only once
    assert monitor.step(scene, SHAPE, 30).new == []  # after a gap it starts again


def test_photo_counts_at_once():
    monitor = Monitor(Rules(), photo=True)
    risks = monitor.step(Scene([person(0.38, vest=False)], [FORKLIFT]), SHAPE, 0).new
    assert [r.kind for r in risks] == ["no_vest", "near_forklift"]


def test_only_moving_forklifts_are_dangerous():
    parked, moving = Monitor(Rules()), Monitor(Rules())
    seen = []
    for i in range(8):
        now = i * 0.5
        assert parked.step(Scene([person(0.38)], [FORKLIFT]), SHAPE, now).risks == []
        box = (0.6 - i * 0.03, 0.3, 0.9 - i * 0.03, 0.8)
        seen += moving.step(Scene([person(0.38)], [box]), SHAPE, now).new
    assert [r.kind for r in seen] == ["near_forklift"]


def test_faces_are_hidden():
    picture = np.random.default_rng(1).integers(0, 255, (200, 300, 3), np.uint8)
    someone = Person((0.4, 0.1, 0.6, 0.9), True, True, False)
    private = hide_faces(picture, [someone])
    head = private[22:55, 135:165]
    assert len(np.unique(head.reshape(-1, 3), axis=0)) <= 16
    assert (private[100:] == picture[100:]).all()


def test_face_at_the_edge_of_the_picture_is_hidden():
    """The camera sees only a part of this person, so the head is not in the middle of the box."""
    picture = np.random.default_rng(1).integers(0, 255, (200, 300, 3), np.uint8)
    private = hide_faces(picture, [Person((0.0, 0.2, 0.3, 1.0), True, False, False)])
    assert len(np.unique(private[42:100, 60:90].reshape(-1, 3), axis=0)) <= 16
    assert (private[110:] == picture[110:]).all()


def test_one_wrong_answer_of_the_network_does_not_count():
    limit = load_model_card()["gear"]["helmet"]["limit"]

    def seen(helmet: float) -> Scene:
        person = Person((0.1, 0.4, 0.18, 0.8), helmet >= limit, True, False, (helmet, 0.99))
        return Scene([person], [])

    monitor = Monitor(Rules())
    for i, helmet in enumerate([0.99, 0.98, limit - 0.2, 0.99]):
        scene = seen(helmet)
        assert monitor.step(scene, SHAPE, i * 0.25).risks == [] and scene.people[0].helmet
    for i in range(8):  # now the helmet is really gone
        risks = monitor.step(seen(0.05), SHAPE, 1 + i * 0.25).risks
    assert [r.kind for r in risks] == ["no_helmet"]
