"""Finds forklifts with our own network. It works like CenterNet:

One map says for every place "here is the middle of a forklift", two more maps say how wide and how
high it is. There are no anchor boxes, and the highest points of the first map are the answers.
"""

import json
from functools import cache
from pathlib import Path

import cv2
import numpy as np
import onnxruntime

from app.ml.boxes import Box, letterbox, remove_doubles, to_relative

ARTIFACTS = Path(__file__).parent / "artifacts"
SIZE = 320  # pixels of the input
STEP = 8  # one place of the map stands for 8 x 8 pixels


@cache
def load_forklift_model() -> onnxruntime.InferenceSession:
    return onnxruntime.InferenceSession(
        ARTIFACTS / "forklifts.onnx", providers=["CPUExecutionProvider"]
    )


@cache
def load_model_card() -> dict:
    return json.loads((ARTIFACTS / "model_card.json").read_text())


def read_maps(maps: np.ndarray, limit: float) -> tuple[np.ndarray, np.ndarray]:
    """Boxes in pixels of the square and their scores."""
    middle = maps[..., 0]
    highest = cv2.dilate(middle, np.ones((3, 3)))  # a peak is as high as all its neighbours
    rows, columns = np.nonzero((middle >= limit) & (middle == highest))
    width, height = (maps[rows, columns, 1:3] * SIZE).T
    x, y = (columns + maps[rows, columns, 3]) * STEP, (rows + maps[rows, columns, 4]) * STEP
    boxes = np.column_stack([x - width / 2, y - height / 2, x + width / 2, y + height / 2])
    return boxes, middle[rows, columns]


def find_forklifts(picture: np.ndarray, limit: float | None = None) -> list[tuple[Box, float]]:
    limit = load_model_card()["forklifts"]["limit"] if limit is None else limit
    square, scale = letterbox(picture, SIZE)
    session = load_forklift_model()
    rgb = cv2.cvtColor(square, cv2.COLOR_BGR2RGB)[None].astype(np.float32)
    maps = session.run(None, {session.get_inputs()[0].name: rgb})[0][0]
    boxes, scores = read_maps(maps, limit)
    keep = remove_doubles(boxes, scores, 0.4)
    return [(to_relative(boxes[i], scale, picture), round(float(scores[i]), 3)) for i in keep]
