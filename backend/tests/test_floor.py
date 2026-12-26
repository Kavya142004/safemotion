"""Measuring in metres, with a simulated camera where the real distances are known."""

import math

import numpy as np
import pytest
from pydantic import ValidationError

from app.ml.scene import Person, Scene
from app.services.floor import Floor
from app.services.monitor import Monitor
from app.services.rules import Rules, find_risks

SHAPE = 16 / 9


def see(right: float, away: float, up: float = 0) -> tuple[float, float]:
    """A camera 4 m above the floor that looks 30 degrees down."""
    down, ahead = math.sin(math.radians(30)), math.cos(math.radians(30))
    z = ahead * away + down * (4 - up)
    return 0.5 + 0.7 * right / z, 0.5 + 1.2 * (ahead * (4 - up) - down * away) / z


FLOOR = Floor(points=[see(-1, 6), see(1, 6), see(1, 9), see(-1, 9)], width=2, length=3)


def person_at(right: float, away: float) -> Person:
    (x, bottom), (_, top) = see(right, away), see(right, away, 1.75)
    return Person((x - 0.02, top, x + 0.02, bottom), True, True, False)


def forklift_at(right: float, away: float) -> tuple[float, float, float, float]:
    (left, bottom), (end, _), (_, top) = (
        see(right - 0.6, away),
        see(right + 0.6, away),
        see(right, away, 2.1),
    )
    return left, top, end, bottom


def test_places_on_the_floor():
    assert FLOOR.place(*see(-1, 6)) == pytest.approx((0, 0), abs=0.02)
    assert FLOOR.place(*see(3, 12)) == pytest.approx((4, 6), abs=0.02)
    assert FLOOR.place(0.5, -0.3) is None  # above the horizon of this camera


def test_distance_in_metres():
    forklift = forklift_at(0, 7)
    assert FLOOR.distance(person_at(4, 7).feet, forklift) == pytest.approx(3.4, abs=0.05)
    assert FLOOR.distance(person_at(0, 5).feet, forklift) == pytest.approx(2, abs=0.05)
    assert FLOOR.distance(person_at(0, 11).feet, forklift) == pytest.approx(2, abs=0.1)  # behind it
    rules = Rules(distance=3, floor=FLOOR)
    [risk] = find_risks(Scene([person_at(4, 7), person_at(0, 5)], [forklift]), rules, SHAPE)
    assert risk.person == 1 and risk.detail == "Person 2.0 m away from a forklift"


def test_speed_of_a_forklift():
    monitor = Monitor(Rules(speed=8, floor=FLOOR))
    results = [
        monitor.step(Scene([], [forklift_at(-3 + i * 0.75, 8)]), SHAPE, i * 0.25) for i in range(12)
    ]
    assert results[0].speeds == [None]
    assert results[-1].speeds == [pytest.approx(10.8, abs=0.2)]  # 3 metres per second
    assert [r.kind for result in results for r in result.new] == ["too_fast"]
    slow = Monitor(Rules(speed=8, floor=FLOOR))
    for i in range(9):
        result = slow.step(Scene([], [forklift_at(-3 + i * 0.25, 8)]), SHAPE, i * 0.25)
        assert result.risks == []


def test_a_shaking_box_is_a_parked_forklift():
    random, monitor = np.random.default_rng(3), Monitor(Rules(floor=FLOOR))
    for i in range(12):
        box = tuple(np.array(forklift_at(0, 7)) + random.normal(0, 0.002, 4))
        assert monitor.step(Scene([person_at(1.5, 7)], [box]), SHAPE, i * 0.5).risks == []


def test_wrong_corners():
    points = [see(-1, 6), see(1, 6), see(1, 9), see(-1, 9)]
    with pytest.raises(ValidationError, match="near to the camera"):
        Floor(points=points[2:] + points[:2], width=2, length=3)
    with pytest.raises(ValidationError, match="around a rectangle"):
        Floor(points=[points[0], points[2], points[1], points[3]], width=2, length=3)
    with pytest.raises(ValidationError):
        Floor(points=points, width=0, length=3)
