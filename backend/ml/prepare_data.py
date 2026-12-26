"""Prepares the three data sets.

    python -m ml.prepare_data <forklift folder> <construction site folder> <surveillance folder>

Forklifts: github.com/Nhathuyy/Forklift_Person_Dataset (Apache 2.0), real warehouses and factories.
Construction sites: universe.roboflow.com/roboflow-100/construction-safety-gsnvb (CC BY 4.0) with
boxes for helmet, no helmet, vest, no vest and person.
Surveillance cameras: github.com/wwwwww365/CUMT-HelmeT (only for study and research) with boxes for
heads with and without a helmet at power lines, mines and factories.
"""

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

from app.ml.boxes import letterbox, part_inside
from app.ml.forklifts import SIZE
from app.ml.gear import cut_person
from app.ml.people import find_people

# Names of the first picture of video series that are kept for the test and for the demo
DEMO = {"Pic1 (516).jpg": "dock", "Pic1 (815).jpg": "yard", "Pic1 (924).jpg": "hall",
        "Pic1 (272).jpg": "storage", "Pic1 (994).jpg": "container"}  # fmt: skip
HELMET, NO_HELMET, NO_VEST, PERSON, VEST = range(5)


def read_labels(picture: Path) -> list[tuple[int, tuple]]:
    """One line per box: kind, middle x, middle y, width, height, all from 0 to 1."""
    path = Path(str(picture.parent).replace("images", "labels")) / f"{picture.stem}.txt"
    result = []
    for line in path.read_text().splitlines():
        kind, x, y, width, height = map(float, line.split()[:5])
        box = (x - width / 2, y - height / 2, x + width / 2, y + height / 2)
        result.append((int(kind), box))
    return result


def describe(path: Path) -> np.ndarray:
    """A tiny blurred picture as a vector. Two frames of one video have almost the same."""
    small = cv2.resize(cv2.imread(str(path), 0), (32, 24), interpolation=cv2.INTER_AREA)
    values = cv2.GaussianBlur(small.astype(np.float32), (3, 3), 0).ravel()
    values -= values.mean()
    return values / (np.linalg.norm(values) + 1e-6)


def find_series(files: list[Path], alike: float = 0.85) -> np.ndarray:
    """Pictures that look alike get the same number, so a video is never in training and test."""
    vectors = np.stack([describe(f) for f in files])
    number = np.arange(len(files))
    for i, j in zip(*np.where(np.triu(vectors @ vectors.T, 1) > alike), strict=True):
        number[number == number[j]] = number[i]
    return number


def prepare_forklifts(folder: Path, sites: Path) -> None:
    files = sorted(p for p in folder.rglob("images/*/*") if p.suffix.lower() in (".jpg", ".png"))
    rows = pd.DataFrame({"file": [f.name for f in files], "series": find_series(files)})
    size = rows.groupby("series")["file"].transform("size")
    chance = pd.Series(np.random.default_rng(6).random(rows["series"].max() + 1))
    draw = rows["series"].map(chance)
    # The two largest series are factory cameras with hundreds of pictures: only for training
    rows["split"] = np.select([(size < 100) & (draw < 0.15), (size < 100) & (draw < 0.27)],
                              ["test", "validation"], "training")  # fmt: skip
    rows["demo"] = ""
    for name, demo in DEMO.items():
        series = rows.loc[rows["file"] == name, "series"].iloc[0]
        rows.loc[rows["series"] == series, ["split", "demo"]] = ["test", demo]

    # Construction sites without forklifts, so the network learns that a crane is something else
    other = sorted(sites.rglob("train/images/*.jpg"))[::3]
    squares, boxes = [], []
    for number, file in enumerate(files + other):
        picture = cv2.imread(str(file))
        square, scale = letterbox(picture, SIZE)
        squares.append(square[..., ::-1])
        if number < len(files):
            height, width = picture.shape[:2]
            for kind, box in read_labels(file):
                if kind == 0:
                    pixels = np.array(box) * [width, height, width, height] * scale
                    boxes.append([number, *pixels.round(1)])
    more = pd.DataFrame({"file": [f.name for f in other], "split": "training", "demo": ""})
    rows = pd.concat([rows, more], ignore_index=True)
    rows.to_csv("ml/forklifts.csv", index=False)
    pd.DataFrame(boxes, columns=["picture", "left", "top", "right", "bottom"]).to_csv(
        "ml/forklift_boxes.csv", index=False
    )
    np.save("ml/forklifts.npy", np.stack(squares))
    print(rows.groupby("split").size(), rows["demo"].value_counts(), len(boxes), "forklifts")


def look_at_people(file: Path) -> list[tuple]:
    """Cuts out each person as the app does it, and finds the matching labels."""
    picture = cv2.imread(str(file))
    labels = read_labels(file)
    result = []
    for person, _ in find_people(picture):
        part = cut_person(picture, person)
        if part is None:
            continue
        middle = (person[1] + person[3]) / 2
        found = {k for k, box in labels
                 if part_inside(box, person) > 0.7 and (k not in (HELMET, NO_HELMET) or box[1] < middle)}  # fmt: skip
        helmet = {(True, False): 1, (False, True): 0}.get((HELMET in found, NO_HELMET in found), -1)
        vest = {(True, False): 1, (False, True): 0}.get((VEST in found, NO_VEST in found), -1)
        if helmet >= 0 or vest >= 0:
            result.append((part[..., ::-1], helmet, vest))
    return result


def split_sites(folder: Path) -> pd.DataFrame:
    """This data set has its own split. Training pictures that are almost in the test are left out."""
    names = {"train": "training", "valid": "validation", "test": "test"}
    files = sorted(folder.rglob("*/images/*.jpg"))
    rows = pd.DataFrame({"path": files, "split": [names[f.parts[-3]] for f in files]})
    series = find_series(files, 0.93)
    held_out = set(series[rows["split"] != "training"])
    double = (rows["split"] == "training") & pd.Series(series).isin(held_out)
    return rows[~double].assign(source="sites")


def split_cameras(folder: Path) -> pd.DataFrame:
    """Many pictures come from the same camera. A series is only in one of the three parts."""
    files = sorted(folder.rglob("*/images/*.jpg"))
    rows = pd.DataFrame({"path": files, "series": find_series(files, 0.9)})
    size = rows.groupby("series")["path"].transform("size")
    chance = pd.Series(np.random.default_rng(3).random(len(files)))
    draw = rows["series"].map(chance)
    print("largest series:", size.max(), "number of series:", rows["series"].nunique())
    rows["split"] = np.select([(size < 200) & (draw < 0.15), (size < 200) & (draw < 0.25)],
                              ["test", "validation"], "training")  # fmt: skip
    return rows.assign(source="cameras")


def prepare_people(sites: Path, cameras: Path) -> None:
    pictures = pd.concat([split_sites(sites), split_cameras(cameras)], ignore_index=True)
    parts, rows = [], []
    with ThreadPoolExecutor(2) as pool:
        found = pool.map(look_at_people, pictures["path"])
        for picture, people in zip(pictures.itertuples(), found, strict=True):
            for part, helmet, vest in people:
                parts.append(part)
                rows.append([picture.path.name, picture.source, picture.split, helmet, vest])
    frame = pd.DataFrame(rows, columns=["file", "source", "split", "helmet", "vest"])
    np.save("ml/people.npy", np.stack(parts))
    frame.to_csv("ml/people.csv", index=False)
    print(
        frame.groupby(["source", "split"])[["helmet", "vest"]].agg(
            lambda v: v.value_counts().to_dict()
        )
    )


if __name__ == "__main__":
    forklifts, sites, cameras = map(Path, sys.argv[1:4])
    prepare_forklifts(forklifts, sites)
    prepare_people(sites, cameras)
