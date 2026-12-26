"""The safety rules of a camera."""

import math
from dataclasses import dataclass

import cv2
import numpy as np

from app.ml.boxes import Box
from app.ml.scene import Person, Scene
from app.services.floor import Floor

PERSON_HEIGHT = 1.7  # metres. Without a measured floor, people are our ruler.
DEPTH = 3  # a step away from the camera looks about three times shorter than a step to the side


@dataclass
class Rules:
    helmet: bool = True
    vest: bool = True
    distance: float = 3.0  # metres, 0 turns the rule off
    speed: float = 0.0  # km/h for forklifts, 0 turns the rule off. Needs a measured floor.
    zones: list | tuple = ()
    floor: Floor | None = None


@dataclass
class Risk:
    person: int | None  # number in scene.people. None: the forklift itself is the risk
    kind: str
    detail: str
    forklift: int | None = None


def estimate_distance(person: Person, forklift: Box, shape: float) -> float:
    """Metres between a person and a forklift, roughly. `shape` is width / height of the picture."""
    left, _, right, bottom = person.box
    height = max(person.box[3] - person.box[1], 1e-3)
    side = max(forklift[0] - right, left - forklift[2], 0) * shape
    depth = abs(forklift[3] - bottom) * DEPTH
    return math.hypot(side, depth) / height * PERSON_HEIGHT


def measure_distance(person: Person, forklift: Box, shape: float, floor: Floor | None) -> float:
    measured = floor.distance(person.feet, forklift) if floor else None
    return estimate_distance(person, forklift, shape) if measured is None else measured


def in_zone(person: Person, zone: dict) -> bool:
    points = np.array(zone["points"], np.float32)
    return cv2.pointPolygonTest(points, person.feet, False) >= 0


def find_risks(scene: Scene, rules: Rules, shape: float) -> list[Risk]:
    risks = []
    for i, person in enumerate(scene.people):
        if rules.helmet and person.helmet is False and not person.driver:
            risks.append(Risk(i, "no_helmet", "Person without a helmet"))
        if rules.vest and person.vest is False and not person.driver:
            risks.append(Risk(i, "no_vest", "Person without a safety vest"))
        for zone in rules.zones:
            if in_zone(person, zone):
                risks.append(Risk(i, "no_entry", f"Person in the zone “{zone['name']}”"))
        if person.driver or not rules.distance or not scene.forklifts:
            continue
        distances = [measure_distance(person, f, shape, rules.floor) for f in scene.forklifts]
        nearest = min(distances)
        if nearest < rules.distance:
            text = f"Person {'' if rules.floor else 'about '}{nearest:.1f} m away from a forklift"
            risks.append(Risk(i, "near_forklift", text, distances.index(nearest)))
    return risks


def find_fast_forklifts(speeds: list[float | None], limit: float) -> list[Risk]:
    """`speeds` in km/h, None when the floor is not measured."""
    return [
        Risk(None, "too_fast", f"Forklift with {speed:.0f} km/h, allowed are {limit:g} km/h", i)
        for i, speed in enumerate(speeds)
        if limit and speed is not None and speed > limit
    ]
