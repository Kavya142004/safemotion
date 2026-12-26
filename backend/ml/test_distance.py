"""How well can the app measure a distance? A test with simulated cameras.

    python -m ml.test_distance

Real pictures have no distance written on them. So 40 cameras are simulated with different heights,
angles and lenses. People and forklifts stand at random places, and we know the real distance. The
boxes get small random errors like the ones of a network, and the four clicked corners as well.
"""

import json
import math

import cv2
import numpy as np

from app.ml.forklifts import ARTIFACTS
from app.ml.scene import Person
from app.services.floor import Floor
from app.services.rules import estimate_distance

WIDTH, HEIGHT = 1280, 720
CAMERAS, SITUATIONS = 40, 150
BOX_ERROR, CLICK_ERROR = 0.008, 0.004  # part of the picture
LIMIT = 3.0  # metres, the rule of the demo camera
FORKLIFT = (1.2, 2.5, 2.1)  # width, length, height in metres


class SimulatedCamera:
    """Stands at (0, 0) in the given height and looks along y and down."""

    def __init__(self, random: np.random.Generator) -> None:
        self.height = random.uniform(2.5, 6)
        tilt = math.radians(random.uniform(18, 40))
        focal = WIDTH / 2 / math.tan(math.radians(random.uniform(55, 85)) / 2)
        self.lens = np.array([[focal, 0, WIDTH / 2], [0, focal, HEIGHT / 2], [0, 0, 1]])
        down, ahead = math.sin(tilt), math.cos(tilt)
        self.turn = np.array([[1, 0, 0], [0, -down, -ahead], [0, ahead, -down]])

    def see(self, points: np.ndarray) -> np.ndarray:
        """Metres (right, away, up) to parts of the picture."""
        x, y, z = self.lens @ self.turn @ (np.atleast_2d(points) - [0, 0, self.height]).T
        return np.column_stack([x / z / WIDTH, y / z / HEIGHT])

    def box(self, points: np.ndarray) -> np.ndarray:
        seen = self.see(points)
        return np.concatenate([seen.min(0), seen.max(0)])


def block(x: float, y: float, angle: float, size: tuple) -> tuple[np.ndarray, np.ndarray]:
    """Four corners on the floor and all eight corners of a box in the room."""
    half = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]]) * np.array(size[:2]) / 2
    turn = np.array([[math.cos(angle), -math.sin(angle)], [math.sin(angle), math.cos(angle)]])
    floor = half @ turn.T + [x, y]
    low = np.column_stack([floor, np.zeros(4)])
    return floor, np.concatenate([low, low + [0, 0, size[2]]])


def simulate(random: np.random.Generator) -> np.ndarray:
    rows = []
    while len(rows) < CAMERAS * SITUATIONS:
        # Some cameras see too little of the floor for this test, then the next one is tried
        camera = SimulatedCamera(random)
        # The clicked rectangle: 2 x 3 m, in the middle of the picture
        start = camera.height / math.tan(math.radians(45)) + random.uniform(0.5, 2)
        corners = np.array([[-1, start, 0], [1, start, 0], [1, start + 3, 0], [-1, start + 3, 0]])
        clicks = camera.see(corners) + random.normal(0, CLICK_ERROR, (4, 2))
        if clicks.min() < 0 or clicks.max() > 1:
            continue
        floor = Floor(points=clicks.tolist(), width=2, length=3)
        found = [one_situation(random, camera, floor) for _ in range(SITUATIONS * 40)]
        found = [situation for situation in found if situation][:SITUATIONS]
        if len(found) == SITUATIONS:
            rows += found
    return np.array(rows)


def one_situation(random, camera: SimulatedCamera, floor: Floor) -> tuple | None:
    """The real distance, the estimate and the measured value. None: not completely in the picture."""
    x, y = random.uniform(-5, 5), random.uniform(3, 14)
    ground, corners = block(x, y, random.uniform(0, math.pi), FORKLIFT)
    px, py = x + random.uniform(-6, 6), y + random.uniform(-6, 6)
    body = block(px, py, 0, (0.5, 0.3, random.uniform(1.5, 1.95)))[1]
    forklift, person = camera.box(corners), camera.box(body)
    if min(forklift.min(), person.min()) < 0 or max(forklift.max(), person.max()) > 1:
        return None
    real = -cv2.pointPolygonTest(ground.astype(np.float32), (float(px), float(py)), True)
    if real < 0.3:
        return None
    forklift, person = (tuple(b + random.normal(0, BOX_ERROR, 4)) for b in (forklift, person))
    someone = Person(person, None, None, False)
    measured = floor.distance(someone.feet, forklift)
    if measured is None:
        return None
    return real, estimate_distance(someone, forklift, WIDTH / HEIGHT), measured


def judge(real: np.ndarray, answer: np.ndarray) -> dict:
    danger, alarm = real < LIMIT, answer < LIMIT
    return {
        "mean_error": round(float(np.abs(answer - real).mean()), 2),
        "found": round(float(alarm[danger].mean()), 3),
        "false_alarms": round(float(alarm[~danger].mean()), 3),
    }


def main() -> None:
    real, estimated, measured = simulate(np.random.default_rng(8)).T
    card = json.loads((ARTIFACTS / "model_card.json").read_text())
    card["distance"] = {
        "cameras": CAMERAS,
        "situations": len(real),
        "limit": LIMIT,
        "person_as_ruler": judge(real, estimated),
        "measured_floor": judge(real, measured),
    }
    (ARTIFACTS / "model_card.json").write_text(json.dumps(card, indent=1))
    print(json.dumps(card["distance"], indent=1))


if __name__ == "__main__":
    main()
