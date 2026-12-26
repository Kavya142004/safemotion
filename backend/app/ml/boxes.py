"""Small helpers for boxes. A box is (left, top, right, bottom) from 0 to 1."""

import cv2
import numpy as np

Box = tuple[float, float, float, float]


def overlap(a: Box, b: Box) -> float:
    """Intersection over union: 1 is the same box, 0 is no contact."""
    width = min(a[2], b[2]) - max(a[0], b[0])
    height = min(a[3], b[3]) - max(a[1], b[1])
    if width <= 0 or height <= 0:
        return 0.0
    both = width * height
    return both / (area(a) + area(b) - both)


def area(box: Box) -> float:
    return (box[2] - box[0]) * (box[3] - box[1])


def part_inside(inner: Box, outer: Box) -> float:
    """How much of the first box is inside of the second one, 0 to 1."""
    width = min(inner[2], outer[2]) - max(inner[0], outer[0])
    height = min(inner[3], outer[3]) - max(inner[1], outer[1])
    return max(width, 0) * max(height, 0) / max(area(inner), 1e-9)


def letterbox(picture: np.ndarray, size: int) -> tuple[np.ndarray, float]:
    """Makes the picture square without changing its shape. The rest is grey."""
    scale = size / max(picture.shape[:2])
    small = cv2.resize(picture, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    square = np.full((size, size, 3), 114, np.uint8)
    square[: small.shape[0], : small.shape[1]] = small[:size, :size]
    return square, scale


def to_relative(box, scale: float, picture: np.ndarray) -> Box:
    """From pixels of the square to 0..1 of the original picture."""
    height, width = picture.shape[:2]
    values = np.array(box) / scale / [width, height, width, height]
    return tuple(round(float(v), 4) for v in np.clip(values, 0, 1))


def remove_doubles(boxes: np.ndarray, scores: np.ndarray, limit: float) -> list[int]:
    """Non-maximum suppression: of boxes that lie on top of each other only the best stays."""
    if len(boxes) == 0:
        return []
    sizes = np.column_stack([boxes[:, :2], boxes[:, 2:] - boxes[:, :2]])
    return [int(i) for i in cv2.dnn.NMSBoxes(sizes.tolist(), scores.tolist(), 0.0, limit)]
