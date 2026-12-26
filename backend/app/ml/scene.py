"""Puts the answers of the three networks together: who is where, with which safety gear."""

from dataclasses import dataclass

import cv2
import numpy as np

from app.ml.boxes import Box, part_inside
from app.ml.forklifts import find_forklifts, load_model_card
from app.ml.gear import check_gear
from app.ml.people import find_people


@dataclass
class Person:
    box: Box
    helmet: bool | None  # None: too far away to see
    vest: bool | None
    driver: bool  # sits in a forklift
    gear: tuple[float, float] | None = None  # probability of helmet and vest in this picture

    @property
    def feet(self) -> tuple[float, float]:
        return (self.box[0] + self.box[2]) / 2, self.box[3]


@dataclass
class Scene:
    people: list[Person]
    forklifts: list[Box]


def has_gear(gear: tuple[float, float] | None) -> tuple[bool | None, bool | None]:
    """From two probabilities to yes or no. The limits come from the validation pictures."""
    if gear is None:
        return None, None
    card = load_model_card()["gear"]
    return gear[0] >= card["helmet"]["limit"], gear[1] >= card["vest"]["limit"]


def is_driver(person: Box, forklift: Box) -> bool:
    """A driver is inside the box of the forklift, and the feet are higher than the wheels."""
    height = forklift[3] - forklift[1]
    return part_inside(person, forklift) > 0.7 and person[3] < forklift[3] - 0.12 * height


def look(picture: np.ndarray) -> Scene:
    forklifts = [box for box, _ in find_forklifts(picture)]
    boxes = [box for box, _ in find_people(picture)]
    people = []
    for box, gear in zip(boxes, check_gear(picture, boxes), strict=True):
        driver = any(is_driver(box, f) for f in forklifts)
        people.append(Person(box, *has_gear(gear), driver, gear))
    return Scene(people, forklifts)


def head_area(box: Box, width: int, height: int) -> tuple[slice, slice]:
    """Where is the head? Rows and columns of the picture."""
    left, top, right, bottom = np.array(box) * [width, height, width, height]
    size = (bottom - top) * 0.24
    if box[0] < 0.01 or box[2] > 0.99:
        # The picture ends in the middle of this person, so the head can be anywhere in the upper part
        size = (bottom - top) * 0.4
    else:
        middle = (left + right) / 2
        left, right = max(left, middle - size * 0.6), min(right, middle + size * 0.6)
    rows = slice(max(int(top), 0), max(int(top + size), 1))
    return rows, slice(max(int(left), 0), max(int(right) + 1, 1))


def hide_faces(picture: np.ndarray, people: list[Person]) -> np.ndarray:
    """Large pixels over the heads. The colour of a helmet can still be seen, the face cannot."""
    result = picture.copy()
    height, width = picture.shape[:2]
    for person in people:
        area = head_area(person.box, width, height)
        head = result[area]
        if head.size:
            tiny = cv2.resize(head, (4, 4), interpolation=cv2.INTER_AREA)
            result[area] = cv2.resize(tiny, head.shape[1::-1], interpolation=cv2.INTER_NEAREST)
    return result
