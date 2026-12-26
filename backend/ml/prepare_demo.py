"""Makes the example video, its saved results for the start page, and the demo incidents.

    python -m ml.prepare_demo <forklift folder> <folder with photos of building sites>

The networks never saw these pictures in training: the forklift pictures come from the test part, and the building sites are
photos from Open Images that are used only here. Heads are blurred
a little: a face cannot be recognized, but a helmet can still be seen.
"""

import json
import sys
from pathlib import Path

import cv2
import numpy as np

from app.ml.people import find_people
from app.ml.scene import head_area, look
from app.services.floor import Floor
from app.services.live import RunningCheck, check_picture, describe, shrink
from app.services.monitor import Monitor
from app.services.rules import Rules

DATA, PUBLIC = Path("app/data"), Path("../frontend/public")
SECONDS, FPS, SIZE = 1.0, 4, (960, 540)

# The loading dock, in this order. 517 shows it without a forklift.
DOCK = (517, 521, 523, 533, 536, 516, 539, 530, 538, 528, 529, 537, 545)
DOCK_RULES = {
    "helmet": False,
    "vest": True,
    "distance": 2.0,
    # The yellow dock plate. Its size follows from the height of the people who stand near it.
    "floor": {
        "points": [[0.429, 0.833], [0.678, 0.796], [0.59, 0.689], [0.3875, 0.709]],
        "width": 1.8,
        "length": 2.0,
    },
    "zones": [{"name": "Ramp", "points": [[0.36, 0.7], [0.64, 0.69], [0.71, 0.79], [0.42, 0.83]]}],
}
CAMERAS = {
    "Loading dock": DOCK_RULES,
    "Storage hall": {"helmet": False, "vest": True, "distance": 3.0, "zones": []},
    "Building site": {"helmet": True, "vest": True, "distance": 3.0, "zones": []},
}
BACKGROUNDS = {"dock": "517", "hall": "984", "site": "21a1ff69c7cbc3e4"}  # to draw the zones
# camera, picture, days ago, hour, what was done, closed?
INCIDENTS = (
    ("Loading dock", "545", 0, 9, None, False),
    ("Building site", "21a1ff69c7cbc3e4", 1, 15, None, False),
    ("Loading dock", "530", 2, 14, "Talked to both people, they use the footpath now.", False),
    ("Storage hall", "949", 3, 11, None, False),
    ("Building site", "020d49a8bbc0159d", 6, 14, "Helmets handed out at the gate.", True),
    ("Loading dock", "528", 9, 14, "Visitor got a vest at the office.", True),
    ("Storage hall", "933", 13, 10, "Yellow line painted beside the shelf.", True),
    ("Loading dock", "537", 18, 15, "Vests are now next to the door.", True),
)


def make_rules(values: dict) -> Rules:
    floor = values.get("floor")
    return Rules(**values | {"floor": Floor(**floor) if floor else None})


def blur_heads(picture: np.ndarray) -> np.ndarray:
    height, width = picture.shape[:2]
    for box, _ in find_people(picture, 0.3):
        area = head_area(box, width, height)
        size = area[0].stop - area[0].start
        picture[area] = cv2.GaussianBlur(picture[area], (0, 0), max(size / 9, 0.5))
    return picture


def make_video(pictures: list[np.ndarray]) -> None:
    """Each picture stands still for one second. The start page needs the saved results."""
    path = str(PUBLIC / "example.webm")
    video = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"VP80"), FPS, SIZE)
    for picture in pictures:
        for _ in range(int(SECONDS * FPS)):
            video.write(picture)
    video.release()

    rules = make_rules(DOCK_RULES)
    monitor, moments = Monitor(rules), []
    reader, number = cv2.VideoCapture(path), 0
    while True:
        there, picture = reader.read()
        if not there:
            break
        time = number / FPS
        scene = look(picture)
        result = monitor.step(scene, SIZE[0] / SIZE[1], time)
        moment = {"time": time} | describe(scene, result, rules.floor)
        moments.append(moment | {"new": [r.kind for r in result.new]})
        print(time, [r.detail for r in result.risks], "NEW" if result.new else "")
        number += 1
    data = {"zones": DOCK_RULES["zones"], "moments": moments}
    (PUBLIC / "example.json").write_text(json.dumps(data, separators=(",", ":")))
    cv2.imwrite(str(PUBLIC / "example.jpg"), pictures[0], [cv2.IMWRITE_JPEG_QUALITY, 85])


def make_incidents(find: dict) -> None:
    (DATA / "pictures").mkdir(parents=True, exist_ok=True)
    result = []
    for number, (camera, name, days, hour, action, closed) in enumerate(INCIDENTS):
        check = RunningCheck(None, Monitor(make_rules(CAMERAS[camera]), photo=True))
        _, incidents = check_picture(check, shrink(find[name]), 0)
        print(camera, name, [i.kind for i in incidents])
        for i, incident in enumerate(incidents[:2]):
            file = f"{number}-{i}.jpg"
            # The app has hidden the heads that it found. This also blurs people it was not sure about.
            picture = cv2.imdecode(np.frombuffer(incident.picture, np.uint8), cv2.IMREAD_COLOR)
            cv2.imwrite(
                str(DATA / "pictures" / file), blur_heads(picture), [cv2.IMWRITE_JPEG_QUALITY, 85]
            )
            values = {k: getattr(incident, k) for k in ("kind", "detail", "x", "y")}
            result.append({"camera": camera, "picture": file, "days": days, "hour": hour,
                           "action": action, "closed": closed, **values})  # fmt: skip
    (DATA / "demo.json").write_text(json.dumps({"cameras": CAMERAS, "incidents": result}, indent=1))


def main(forklifts: Path, sites: Path) -> None:
    pictures = {
        p.stem.removeprefix("Pic1 (").removesuffix(")"): p
        for p in forklifts.rglob("images/*/Pic1 (*).jpg")
    }
    find = {}
    for name in {str(n) for n in DOCK} | {i[1] for i in INCIDENTS} | set(BACKGROUNDS.values()):
        path = pictures.get(name) or sites / f"{name}.jpg"
        find[name] = cv2.imread(str(path))
    make_video(
        [blur_heads(cv2.resize(find[str(n)], SIZE, interpolation=cv2.INTER_AREA)) for n in DOCK]
    )
    make_incidents(find)
    for camera, name in BACKGROUNDS.items():
        background = blur_heads(cv2.resize(find[name], None, fx=0.75, fy=0.75))
        cv2.imwrite(str(DATA / "pictures" / f"{camera}.jpg"), background)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
