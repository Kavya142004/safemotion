"""Trains the network that sees if a person wears a helmet and a safety vest.

    python -m ml.train_gear

Transfer learning with MobileNetV2. Some people have only one of the two labels, the missing one
does not count in the loss. Half of the training people come from building sites (sharp photos), the
other half from surveillance cameras (small and blurred, only with helmet labels).
"""

import sys

import keras
import numpy as np
import onnx
import pandas as pd
import tensorflow as tf
from keras import layers
from sklearn.metrics import roc_auc_score

from app.ml.forklifts import ARTIFACTS
from app.ml.gear import SIZE, load_gear_model
from ml.train_forklifts import save_card

KINDS = ("helmet", "vest")
SOURCES = ("sites", "cameras")
STEPS = (("new layers", 2, 1e-3, False), ("all layers", 12, 2e-4, True))
PEOPLE_PER_EPOCH = 12_800


def build_model() -> tuple[keras.Model, keras.Model]:
    base = keras.applications.MobileNetV2((SIZE, SIZE, 3), include_top=False)
    photo = keras.Input((SIZE, SIZE, 3))
    x = base(layers.Rescaling(1 / 127.5, -1)(photo), training=False)
    # The head is above and the vest in the middle, so the position in the picture is kept.
    x = layers.Conv2D(64, 1, activation="relu")(x)
    x = layers.Dropout(0.4)(layers.Flatten()(x))
    x = layers.Dropout(0.3)(layers.Dense(64, activation="relu")(x))
    return keras.Model(photo, layers.Dense(2, activation="sigmoid")(x)), base


def loss(truth, answer):
    known = tf.cast(truth >= 0, tf.float32)
    answer = tf.clip_by_value(answer, 1e-6, 1 - 1e-6)
    truth = tf.clip_by_value(truth, 0.03, 0.97)
    entropy = -(truth * tf.math.log(answer) + (1 - truth) * tf.math.log(1 - answer))
    return tf.reduce_sum(entropy * known) / tf.maximum(tf.reduce_sum(known), 1)


def change(photo, truth):
    photo = tf.image.random_flip_left_right(tf.cast(photo, tf.float32))
    size = tf.random.uniform([], int(0.8 * SIZE), SIZE + 1, tf.int32)
    photo = tf.image.resize(tf.image.random_crop(photo, (size, size, 3)), (SIZE, SIZE))
    small = tf.random.uniform([], 32, SIZE, tf.int32)  # people far away have few pixels
    photo = tf.image.resize(tf.image.resize(photo, (small, small), antialias=True), (SIZE, SIZE))
    photo = tf.image.random_brightness(photo, 40)
    photo = tf.image.random_contrast(photo, 0.6, 1.4)
    photo = tf.image.random_saturation(tf.clip_by_value(photo, 0, 255) / 255, 0.5, 1.5) * 255
    return tf.clip_by_value(photo, 0, 255), truth


def measure(truth: np.ndarray, answer: np.ndarray, limit: float) -> dict:
    """An alarm means: the helmet or vest is missing."""
    known = truth >= 0
    truth, alarm = truth[known], answer[known] < limit
    missing = truth == 0
    return {
        "people": int(known.sum()),
        "without": int(missing.sum()),
        "auc": round(float(roc_auc_score(truth, answer[known])), 4),
        "found": round(float(alarm[missing].mean()), 4),
        "false_alarms": round(float(alarm[~missing].mean()), 4),
        "accuracy": round(float((alarm == missing).mean()), 4),
    }


def draw_chance(rows: pd.DataFrame) -> np.ndarray:
    """Both sources are drawn equally often, and people without a helmet more often than they are."""
    weight = np.where(rows["helmet"] == 0, 0.4, 0.6)
    group = rows.groupby([rows["source"], rows["helmet"] == 0])["file"].transform("size")
    return weight / group / (weight / group).sum()


def main() -> None:
    keras.utils.set_random_seed(4)
    rows, people = pd.read_csv("ml/people.csv"), np.load("ml/people.npy")
    labels = rows[list(KINDS)].to_numpy(np.float32)
    if "evaluate" in sys.argv:  # only measure the finished network
        return evaluate(people, labels, rows, build_model()[0].count_params())

    train = np.flatnonzero(rows["split"] == "training")
    chance = draw_chance(rows.iloc[train])
    data = tf.data.Dataset.from_generator(
        lambda: iter(np.random.choice(train, PEOPLE_PER_EPOCH, p=chance)),
        output_signature=tf.TensorSpec((), tf.int64),
    )
    data = data.map(
        lambda i: tf.numpy_function(lambda k: (people[k], labels[k]), [i], (tf.uint8, tf.float32))
    )
    data = data.map(lambda p, y: (tf.ensure_shape(p, (SIZE, SIZE, 3)), tf.ensure_shape(y, (2,))))
    data = data.map(change, tf.data.AUTOTUNE).batch(32).prefetch(4)
    validation = np.flatnonzero(rows["split"] == "validation")
    check = (people[validation].astype(np.float32), labels[validation])

    model, base = build_model()
    best = keras.callbacks.ModelCheckpoint("ml/gear.keras", save_best_only=True)
    for name, epochs, rate, all_layers in STEPS:
        base.trainable = all_layers
        print(name, flush=True)
        steps = PEOPLE_PER_EPOCH // 32
        model.compile(
            keras.optimizers.Adam(keras.optimizers.schedules.CosineDecay(rate, epochs * steps)),
            loss,
        )
        model.fit(data, epochs=epochs, validation_data=check, callbacks=[best], verbose=2)
    model = keras.models.load_model("ml/gear.keras", custom_objects={"loss": loss})
    model.predict(check[0][:1], verbose=0)
    path = str(ARTIFACTS / "gear.onnx")
    model.export(path, format="onnx", verbose=False)
    file = onnx.load(path)
    del file.graph.input[1:]
    onnx.save(file, path)
    evaluate(people, labels, rows, model.count_params())


def evaluate(people: np.ndarray, labels: np.ndarray, rows: pd.DataFrame, weights: int) -> None:
    """Chooses the limits with the validation people and measures with the test people."""
    session = load_gear_model()
    name = session.get_inputs()[0].name
    # In small parts, because all pictures together need too much memory
    answers = np.concatenate(
        [
            session.run(None, {name: people[i : i + 64].astype(np.float32)})[0]
            for i in range(0, len(people), 64)
        ]
    )
    training = rows[rows["split"] == "training"]
    card = {"weights": weights, "training": training["source"].value_counts().to_dict()}
    for i, kind in enumerate(KINDS):
        sources = [s for s in SOURCES if (rows.loc[rows["source"] == s, kind] >= 0).any()]
        parts = {
            (split, source): (labels[chosen, i], answers[chosen, i])
            for split in ("validation", "test")
            for source in sources
            for chosen in [(rows["split"] == split) & (rows["source"] == source)]
        }
        choices = np.arange(0.1, 0.96, 0.05).round(2)
        balance = []
        for limit in choices:
            results = [measure(*parts["validation", s], limit) for s in sources]
            balance.append(sum(r["found"] - r["false_alarms"] for r in results))
        limit = float(choices[int(np.argmax(balance))])
        card[kind] = {"limit": limit} | {s: measure(*parts["test", s], limit) for s in sources}
    save_card("gear", card)


if __name__ == "__main__":
    main()
