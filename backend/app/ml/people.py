"""Finds people with YOLOX-tiny, a ready network (Megvii, Apache 2.0) that knows 80 kinds of things."""

from functools import cache
from pathlib import Path

import numpy as np
import onnxruntime

from app.ml.boxes import Box, letterbox, remove_doubles, to_relative

SIZE = 416
LIMIT = 0.4
PERSON = 0  # the first of the 80 kinds


@cache
def load_people_model() -> onnxruntime.InferenceSession:
    path = Path(__file__).parent / "artifacts" / "people.onnx"
    return onnxruntime.InferenceSession(path, providers=["CPUExecutionProvider"])


@cache
def places() -> tuple[np.ndarray, np.ndarray]:
    """The network looks at the picture with three grids. This gives the corner and size of each cell."""
    corners, steps = [], []
    for step in (8, 16, 32):
        count = SIZE // step
        y, x = np.mgrid[:count, :count]
        corners.append(np.column_stack([x.ravel(), y.ravel()]))
        steps.append(np.full((count * count, 1), step))
    return np.concatenate(corners), np.concatenate(steps)


def find_people(picture: np.ndarray, limit: float = LIMIT) -> list[tuple[Box, float]]:
    square, scale = letterbox(picture, SIZE)
    session = load_people_model()
    data = square.transpose(2, 0, 1)[None].astype(np.float32)  # this network wants BGR
    answer = session.run(None, {session.get_inputs()[0].name: data})[0][0]
    scores = answer[:, 4] * answer[:, 5 + PERSON]
    good = scores >= limit
    corners, steps = places()
    middle = (answer[good, :2] + corners[good]) * steps[good]
    size = np.exp(answer[good, 2:4]) * steps[good]
    boxes, scores = np.hstack([middle - size / 2, middle + size / 2]), scores[good]
    keep = remove_doubles(boxes, scores, 0.5)
    return [(to_relative(boxes[i], scale, picture), round(float(scores[i]), 3)) for i in keep]
