"""Trains the forklift detector.

    python -m ml.train_forklifts

MobileNetV2 (ImageNet weights) makes the picture small, two steps make it larger again. The answer
has 40 x 40 places with five numbers: middle of a forklift, width, height and the exact position.
"""

import json
from datetime import date

import keras
import numpy as np
import onnx
import pandas as pd
import tensorflow as tf
from keras import layers

from app.ml.boxes import overlap, remove_doubles
from app.ml.forklifts import ARTIFACTS, SIZE, STEP, load_forklift_model, read_maps

PLACES = SIZE // STEP
BATCH = 16
# Epochs, learning rate, all layers? First only the new layers learn, because their wrong answers at the
# beginning would destroy what the encoder already knows.
STAGES = ((5, 1e-3, False), (15, 2e-4, True))
SKIPS = ("block_6_expand_relu", "block_13_expand_relu", "out_relu")  # 1/8, 1/16, 1/32


def build_model() -> keras.Model:
    base = keras.applications.MobileNetV2((SIZE, SIZE, 3), include_top=False)
    encoder = keras.Model(base.input, [base.get_layer(name).output for name in SKIPS])
    photo = keras.Input((SIZE, SIZE, 3))
    *features, x = encoder(layers.Rescaling(1 / 127.5, -1)(photo), training=False)
    x = layers.Conv2D(160, 1, activation="relu")(x)
    for filters, feature in zip((128, 96), reversed(features), strict=True):
        x = layers.UpSampling2D(interpolation="bilinear")(x)
        x = layers.Concatenate()([x, layers.Conv2D(filters, 1, activation="relu")(feature)])
        x = layers.SeparableConv2D(filters, 3, padding="same", use_bias=False)(x)
        x = layers.ReLU()(layers.BatchNormalization()(x))
    x = layers.SeparableConv2D(96, 3, padding="same", activation="relu")(x)
    # At the start almost every place has to say "no forklift", so the bias is negative.
    rare = keras.initializers.Constant(-2.2)
    middle = layers.Conv2D(1, 1, activation="sigmoid", bias_initializer=rare)(x)
    size = layers.Conv2D(2, 1, activation="sigmoid")(x)
    exact = layers.Conv2D(2, 1, activation="sigmoid")(x)
    return keras.Model(photo, layers.Concatenate()([middle, size, exact]))


def make_target(boxes: np.ndarray) -> np.ndarray:
    """A soft hill around the middle of each forklift. The size counts only in the middle."""
    target = np.zeros((PLACES, PLACES, 6), np.float32)
    rows, columns = np.mgrid[:PLACES, :PLACES]
    for left, top, right, bottom in boxes:
        x, y = (left + right) / 2 / STEP, (top + bottom) / 2 / STEP
        column, row = min(int(x), PLACES - 1), min(int(y), PLACES - 1)
        width, height = max((right - left) / STEP / 8, 0.7), max((bottom - top) / STEP / 8, 0.7)
        hill = np.exp(-(((columns - column) / width) ** 2 + ((rows - row) / height) ** 2) / 2)
        target[..., 0] = np.maximum(target[..., 0], hill)
        size = ((right - left) / SIZE, (bottom - top) / SIZE)
        target[row, column, 1:] = [*size, x - column, y - row, 1]
    return target


def loss(target, answer):
    """Focal loss for the hills (as in CenterNet) and the absolute error of size and position."""
    truth, guess = target[..., 0], tf.clip_by_value(answer[..., 0], 1e-4, 1 - 1e-4)
    is_middle = tf.cast(truth > 0.999, tf.float32)
    hit = is_middle * (1 - guess) ** 2 * tf.math.log(guess)
    miss = (1 - is_middle) * (1 - truth) ** 4 * guess**2 * tf.math.log(1 - guess)
    count = tf.maximum(tf.reduce_sum(is_middle), 1)
    error = tf.abs(target[..., 1:5] - answer[..., 1:]) * target[..., 5:]
    return (-tf.reduce_sum(hit + miss) + 5 * tf.reduce_sum(error)) / count


class Pictures(keras.utils.PyDataset):
    def __init__(self, pictures: np.ndarray, boxes: dict, rows: np.ndarray):
        super().__init__(workers=2)
        self.pictures, self.boxes, self.rows = pictures, boxes, rows

    def __len__(self):
        return len(self.rows) // BATCH

    def on_epoch_end(self):
        np.random.shuffle(self.rows)

    def __getitem__(self, index):
        chosen = self.rows[index * BATCH : (index + 1) * BATCH]
        photos, targets = zip(*(self.change(i) for i in chosen), strict=True)
        return np.stack(photos), np.stack(targets)

    def change(self, i: int) -> tuple[np.ndarray, np.ndarray]:
        """Another size, position, side and light in every epoch."""
        random = np.random.default_rng()
        zoom = random.uniform(0.6, 1.5)
        moved = random.uniform(-0.2, 0.2, 2) * SIZE + (1 - zoom) * SIZE / 2
        ends = np.arange(SIZE) + 0.5
        source = ((ends - moved[0]) / zoom, (ends - moved[1]) / zoom)
        x, y = (np.floor(s).astype(int) for s in source)
        photo = np.full((SIZE, SIZE, 3), 114, np.float32)
        inside = np.ix_((y >= 0) & (y < SIZE), (x >= 0) & (x < SIZE))
        photo[inside] = self.pictures[i][np.ix_(y[(y >= 0) & (y < SIZE)], x[(x >= 0) & (x < SIZE)])]
        old = self.boxes.get(i, np.zeros((0, 4)))
        new = np.clip(old * zoom + np.tile(moved, 2), 0, SIZE)
        lost = (new[:, 2] - new[:, 0]) * (new[:, 3] - new[:, 1]) < 0.4 * zoom**2 * (
            (old[:, 2] - old[:, 0]) * (old[:, 3] - old[:, 1])
        )
        new = new[~lost]
        if random.random() < 0.5:
            photo, new = (
                photo[:, ::-1],
                np.column_stack([SIZE - new[:, 2], new[:, 1], SIZE - new[:, 0], new[:, 3]]),
            )
        photo = (photo - 128) * random.uniform(0.6, 1.4) + 128 + random.uniform(-35, 35, 3) * 0.6
        return np.clip(photo, 0, 255).astype(np.float32), make_target(new)


def find_all(session, pictures: np.ndarray) -> list[list[tuple]]:
    """All answers from 5% on, for the evaluation."""
    name = session.get_inputs()[0].name
    result = []
    for picture in pictures:
        boxes, scores = read_maps(
            session.run(None, {name: picture[None].astype(np.float32)})[0][0], 0.05
        )
        keep = remove_doubles(boxes, scores, 0.4)
        result.append([(tuple(boxes[i]), float(scores[i])) for i in keep])
    return result


def score_answers(answers: list, truth: list[np.ndarray]) -> pd.DataFrame:
    """Every answer, the best first: is there a real forklift with at least 50% overlap?"""
    rows = []
    for found, real in zip(answers, truth, strict=True):
        free = list(range(len(real)))
        for box, score in sorted(found, key=lambda f: -f[1]):
            best = max(free, key=lambda i: overlap(box, tuple(real[i])), default=None)
            right = best is not None and overlap(box, tuple(real[best])) >= 0.5
            if right:
                free.remove(best)
            rows.append((score, right))
    return pd.DataFrame(rows, columns=["score", "right"]).sort_values("score", ascending=False)


def measure(answers: list, truth: list[np.ndarray], limit: float | None) -> dict:
    table, total = score_answers(answers, truth), sum(map(len, truth))
    right = table["right"].cumsum().to_numpy()
    precision, recall = right / np.arange(1, len(table) + 1), right / total
    if limit is None:
        limit = float(
            table["score"].iloc[(2 * precision * recall / (precision + recall + 1e-9)).argmax()]
        )
    last = max(int((table["score"] >= limit).sum()) - 1, 0)
    best = np.maximum.accumulate(precision[::-1])[::-1]  # area under the precision-recall curve
    return {
        "pictures": len(truth),
        "forklifts": total,
        "average_precision": round(float(np.sum(np.diff(recall, prepend=0) * best)), 4),
        "found": round(float(recall[last]), 4),
        "right_alarms": round(float(precision[last]), 4),
        "limit": round(limit, 3),
    }


class WatchEncoder(keras.callbacks.Callback):
    """A learning rate that is too high can kill the deep layers: then every photo gives the same numbers,
    and only the loss, which gets a little better every time, does not show it."""

    def __init__(self, encoder: keras.Model, photos: np.ndarray):
        super().__init__()
        self.encoder, self.photos = encoder, photos.astype(np.float32) / 127.5 - 1

    def on_epoch_end(self, epoch, logs=None):
        numbers = self.encoder.predict_on_batch(self.photos)[-1].mean((1, 2))
        difference = float(numbers.std(0).mean())
        print(f"difference between photos in the deepest layer: {difference:.4f}")
        if difference < 0.001:
            raise RuntimeError("The deep layers of the encoder are dead.")


def train(model: keras.Model, data: keras.utils.PyDataset, photos: np.ndarray) -> None:
    encoder = next(layer for layer in model.layers if isinstance(layer, keras.Model))
    for epochs, rate, all_layers in STAGES:
        encoder.trainable = all_layers
        schedule = keras.optimizers.schedules.CosineDecay(rate, epochs * len(data))
        model.compile(keras.optimizers.AdamW(schedule, weight_decay=1e-4), loss)
        model.fit(data, epochs=epochs, callbacks=[WatchEncoder(encoder, photos)], verbose=2)


def main() -> None:
    keras.utils.set_random_seed(4)
    rows, pictures = pd.read_csv("ml/forklifts.csv"), np.load("ml/forklifts.npy", mmap_mode="r")
    table = pd.read_csv("ml/forklift_boxes.csv")
    boxes = {i: group.iloc[:, 1:].to_numpy() for i, group in table.groupby("picture")}
    parts = {name: np.flatnonzero(rows["split"] == name) for name in rows["split"].unique()}
    data = Pictures(pictures, boxes, parts["training"].copy())

    model = build_model()
    train(model, data, pictures[parts["validation"][:16]])
    model.save("ml/forklifts.keras", include_optimizer=False)
    model.predict(np.zeros((1, SIZE, SIZE, 3)), verbose=0)
    path = str(ARTIFACTS / "forklifts.onnx")
    model.export(path, format="onnx", verbose=False)
    file = onnx.load(path)
    del file.graph.input[1:]
    onnx.save(file, path)

    empty = np.zeros((0, 4))
    results, limit = {}, None
    for name in ("validation", "test"):  # the limit comes from the validation pictures
        truth = [boxes.get(i, empty) for i in parts[name]]
        results[name] = measure(
            find_all(load_forklift_model(), pictures[parts[name]]), truth, limit
        )
        limit = results[name].pop("limit")
    card = {
        "limit": limit,
        "weights": model.count_params(),
        "training": len(parts["training"]),
        **results,
    }
    save_card("forklifts", card)


def save_card(name: str, card: dict) -> None:
    path = ARTIFACTS / "model_card.json"
    cards = json.loads(path.read_text()) if path.exists() else {}
    path.write_text(json.dumps(cards | {name: card, "version": date.today().isoformat()}, indent=1))
    print(json.dumps(card, indent=1))


if __name__ == "__main__":
    main()
