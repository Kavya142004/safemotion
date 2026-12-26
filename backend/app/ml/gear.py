"""Does a person wear a helmet and a safety vest? Our own network looks at each person alone."""

from functools import cache
from pathlib import Path

import cv2
import numpy as np
import onnxruntime

from app.ml.boxes import Box

SIZE = 128
MIN_HEIGHT = 40  # pixels. A smaller person has too few details.


@cache
def load_gear_model() -> onnxruntime.InferenceSession:
    path = Path(__file__).parent / "artifacts" / "gear.onnx"
    return onnxruntime.InferenceSession(path, providers=["CPUExecutionProvider"])


def cut_person(picture: np.ndarray, box: Box) -> np.ndarray | None:
    """The upper 70% of a person with a small border, as a square."""
    height, width = picture.shape[:2]
    left, top, right, bottom = np.array(box) * [width, height, width, height]
    if bottom - top < MIN_HEIGHT:
        return None
    border = 0.08 * (bottom - top)
    bottom = top + 0.7 * (bottom - top)
    x = slice(max(int(left - border), 0), int(right + border))
    y = slice(max(int(top - border), 0), int(bottom))
    return cv2.resize(picture[y, x], (SIZE, SIZE), interpolation=cv2.INTER_AREA)


def check_gear(picture: np.ndarray, boxes: list[Box]) -> list[tuple[float, float] | None]:
    """Probability of a helmet and of a vest for each person. None: too small to see."""
    parts = [cut_person(picture, box) for box in boxes]
    seen = [i for i, part in enumerate(parts) if part is not None]
    result: list[tuple[float, float] | None] = [None] * len(boxes)
    if seen:
        batch = np.stack([parts[i][..., ::-1] for i in seen]).astype(np.float32)
        session = load_gear_model()
        answers = session.run(None, {session.get_inputs()[0].name: batch})[0]
        for i, (helmet, vest) in zip(seen, answers, strict=True):
            result[i] = round(float(helmet), 3), round(float(vest), 3)
    return result
