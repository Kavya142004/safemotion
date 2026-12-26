"""From the picture to the floor, in metres.

The user clicks the four corners of a rectangle on the floor and types its size, for example a
painted parking area. Four pairs of points are enough for the perspective transformation (a
homography) that turns every point of the floor in the picture into metres.
"""

from functools import cached_property

import cv2
import numpy as np
from pydantic import BaseModel, Field, field_validator

from app.ml.boxes import Box

FORKLIFT_LENGTH = 2.0  # metres. We see only the front edge, the machine goes on behind it.
FARTHEST = 60.0  # metres from the rectangle. Farther away one pixel is already many metres.


class Floor(BaseModel):
    """Corners from 0 to 1 in this order: near left, near right, far right, far left."""

    points: list[tuple[float, float]] = Field(min_length=4, max_length=4)
    width: float = Field(gt=0.2, le=50)  # near left to near right, in metres
    length: float = Field(gt=0.2, le=50)  # away from the camera

    @field_validator("points")
    @classmethod
    def is_a_floor(cls, points):
        if any(not (0 <= value <= 1) for point in points for value in point):
            raise ValueError("Points must be from 0 to 1.")
        shape = np.array(points, np.float32)
        if not cv2.isContourConvex(shape) or cv2.contourArea(shape) < 0.002:
            raise ValueError("The four corners must go around a rectangle on the floor.")
        if (shape[0, 1] + shape[1, 1]) <= (shape[2, 1] + shape[3, 1]):
            raise ValueError("Start with the two corners that are near to the camera.")
        return points

    @cached_property
    def matrix(self) -> np.ndarray:
        metres = [[0, 0], [self.width, 0], [self.width, self.length], [0, self.length]]
        return cv2.getPerspectiveTransform(np.float32(self.points), np.float32(metres))

    @cached_property
    def side(self) -> float:
        """The sign of the third number for points in front of the horizon."""
        return float(np.sign(self.matrix[2] @ [*np.mean(self.points, axis=0), 1]))

    def place(self, x: float, y: float) -> tuple[float, float] | None:
        """Metres to the right and away from the first corner. None: above the horizon or too far."""
        right, away, scale = self.matrix @ [x, y, 1]
        if scale * self.side <= 1e-6:
            return None
        right, away = float(right / scale), float(away / scale)
        if max(abs(right), abs(away)) > FARTHEST:
            return None
        return round(right, 2), round(away, 2)

    def footprint(self, forklift: Box) -> np.ndarray | None:
        """Points on the floor under a forklift: its front edge, and the same edge 1 and 2 m behind."""
        left, _, right, bottom = forklift
        edge = [self.place(x, bottom) for x in np.linspace(left, right, 5)]
        middle, behind = edge[2], self.place((left + right) / 2, bottom - 0.01)
        if None in edge or behind is None:
            return None
        away = np.subtract(behind, middle)
        away = away / max(np.linalg.norm(away), 1e-6)
        steps = np.linspace(0, FORKLIFT_LENGTH, 3)
        return np.concatenate([np.array(edge) + away * step for step in steps])

    def distance(self, feet: tuple[float, float], forklift: Box) -> float | None:
        """Metres between the feet of a person and the nearest point under the forklift."""
        person, points = self.place(*feet), self.footprint(forklift)
        if person is None or points is None:
            return None
        return float(np.linalg.norm(points - person, axis=1).min())
