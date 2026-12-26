"""Watches a sequence of pictures. A risk becomes an incident only when it lasts.

One wrong answer of a network in one picture is normal. So every person gets a number that stays the
same from picture to picture. The answers about helmet and vest are averaged for each person, and a
risk has to be seen for a while with the same person.
"""

import math
from dataclasses import dataclass, field

from app.ml.boxes import Box
from app.ml.scene import Person, Scene, has_gear
from app.services.floor import Floor
from app.services.rules import Risk, Rules, find_fast_forklifts, find_risks

HOLD = 1.5  # seconds until a risk is an incident
GAP = 1.2  # a person or risk may be invisible for this long
AGAIN = 60  # the same risk of the same person is reported once a minute
FAR = 1.5  # widths of the box. Farther away is another person.
MOVING = 0.15  # speed of a forklift: parts of its own width per second
WALKING_PACE = 1.5  # km/h. A slower forklift on a measured floor is parked, its box only shakes.
MEMORY = 1.0  # seconds. Older answers about helmet and vest count less and less.
WINDOW = 1.5  # seconds of the way of a forklift that are used for its speed


@dataclass
class Track:
    number: int
    box: Box
    seen: float  # second of the last picture
    speed: float = 0.0
    gear: tuple[float, float] | None = None  # average probability of helmet and vest
    way: list[tuple[float, float, float]] = field(default_factory=list)  # second, x and y in metres

    def add_gear(self, gear: tuple[float, float], passed: float) -> None:
        keep = 0.0 if self.gear is None else math.exp(-passed / MEMORY)
        old = self.gear or gear
        self.gear = tuple(keep * a + (1 - keep) * b for a, b in zip(old, gear, strict=True))

    def km_per_hour(self, box: Box, floor: Floor | None, now: float) -> float | None:
        """Speed on the measured floor. None: no floor, or not seen long enough."""
        place = floor and floor.place((box[0] + box[2]) / 2, box[3])
        if place is None:
            return None
        self.way = [p for p in self.way if now - p[0] <= WINDOW] + [(now, *place)]
        begin, x, y = self.way[0]
        if now - begin < WINDOW / 2:
            return None
        return math.dist((x, y), place) / (now - begin) * 3.6


@dataclass
class Tracker:
    """Connects each box with the nearest box of the last picture."""

    tracks: list[Track] = field(default_factory=list)
    count: int = 0

    def follow(self, boxes: list[Box], now: float) -> list[Track]:
        self.tracks = [t for t in self.tracks if now - t.seen <= GAP + 1]
        pairs = sorted(
            (distance(track.box, box), i, j)
            for i, track in enumerate(self.tracks)
            for j, box in enumerate(boxes)
        )
        result: dict[int, Track] = {}
        used = set()
        for value, i, j in pairs:
            if value > FAR or i in used or j in result:
                continue
            track = self.tracks[i]
            passed = max(now - track.seen, 0.05)
            # The average of old and new speed, because boxes shake a little
            track.speed = (track.speed + value / passed) / 2
            track.box, track.seen = boxes[j], now
            used.add(i)
            result[j] = track
        for j, box in enumerate(boxes):
            if j not in result:
                self.count += 1
                result[j] = Track(self.count, box, now)
                self.tracks.append(result[j])
        return [result[j] for j in range(len(boxes))]


def distance(a: Box, b: Box) -> float:
    """How far the middle moved, in widths of the box."""
    width = max(a[2] - a[0], b[2] - b[0], 0.02)
    x, y = (a[0] + a[2] - b[0] - b[2]) / 2, (a[1] + a[3] - b[1] - b[3]) / 2
    return math.hypot(x, y) / width


def remember_gear(person: Person, track: Track, passed: float) -> None:
    """Replaces the answer of one picture with the average of this person."""
    if person.gear is not None:
        track.add_gear(person.gear, passed)
        person.helmet, person.vest = has_gear(track.gear)


def is_moving(track: Track, speed: float | None) -> bool:
    return track.speed > MOVING if speed is None else speed > WALKING_PACE


@dataclass
class Result:
    numbers: list[int]  # of the people
    speeds: list[float | None]  # of the forklifts, km/h
    risks: list[Risk]
    new: list[Risk]  # these risks have lasted long enough and become incidents


@dataclass
class Monitor:
    rules: Rules
    photo: bool = False  # a single photo has no time, so every risk counts at once
    people: Tracker = field(default_factory=Tracker)
    forklifts: Tracker = field(default_factory=Tracker)
    last: float = 0.0  # second of the last picture
    since: dict = field(default_factory=dict)  # (person, kind) -> first and last second
    reported: dict = field(default_factory=dict)  # (person, kind) -> second of the report

    def step(self, scene: Scene, shape: float, now: float) -> Result:
        # Two pictures of one person are not independent, so the time between them counts.
        passed, self.last = now - self.last, now
        people = self.people.follow([p.box for p in scene.people], now)
        forklifts = self.forklifts.follow(scene.forklifts, now)
        for person, track in zip(scene.people, people, strict=True):
            remember_gear(person, track, passed)
        speeds = [
            track.km_per_hour(box, self.rules.floor, now)
            for track, box in zip(forklifts, scene.forklifts, strict=True)
        ]
        risks = [
            risk
            for risk in find_risks(scene, self.rules, shape)
            # A parked forklift is not a danger. In a photo we cannot know, so it counts.
            if risk.forklift is None
            or self.photo
            or is_moving(forklifts[risk.forklift], speeds[risk.forklift])
        ] + find_fast_forklifts(speeds, self.rules.speed)
        new = []
        for risk in risks:
            who = forklifts[risk.forklift] if risk.person is None else people[risk.person]
            if self.is_new(who.number, risk.kind, now):
                new.append(risk)
        return Result([p.number for p in people], speeds, risks, new)

    def is_new(self, person: int, kind: str, now: float) -> bool:
        key = person, kind
        first, last = self.since.get(key, (now, now))
        if now - last > GAP:
            first = now
        self.since[key] = first, now
        if not self.photo and now - first < HOLD:
            return False
        if now - self.reported.get(key, -math.inf) < AGAIN:
            return False
        self.reported[key] = now
        return True
