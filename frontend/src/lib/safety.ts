import type { Tone } from "../components/ui";

export type Kind =
  "no_helmet" | "no_vest" | "near_forklift" | "no_entry" | "too_fast";
export type Box = [number, number, number, number]; // left, top, right, bottom from 0 to 1
export type Point = [number, number];
export type Zone = { name: string; points: Point[] };
/** A rectangle on the floor with its real size in metres. */
export type Floor = { points: Point[]; width: number; length: number };

export type Person = {
  box: Box;
  helmet: boolean | null; // null: too far away to see
  vest: boolean | null;
  driver: boolean;
  number: number;
  place: Point | null; // metres on the measured floor
};
export type Forklift = {
  box: Box;
  speed: number | null; // km/h, null without a measured floor
  place: Point | null;
};
export type Risk = {
  person: number | null; // place in the list of people. null: the forklift itself
  kind: Kind;
  detail: string;
  forklift: number | null;
};
export type Scene = { people: Person[]; forklifts: Forklift[]; risks: Risk[] };
export type Answer = Scene & { incidents: Incident[]; milliseconds: number };
/** A network camera that the server watches by itself. */
export type Stream = {
  state: "connecting" | "running" | "lost";
  at: string | null;
  answer: Scene | null;
  picture: string;
};

export type Camera = {
  id: string;
  name: string;
  helmet: boolean;
  vest: boolean;
  distance: number;
  speed: number;
  floor: Floor | null;
  address: string | null;
  zones: Zone[];
  created_at: string;
};

export type Incident = {
  id: string;
  camera: { id: string; name: string };
  kind: Kind;
  detail: string;
  x: number;
  y: number;
  action: string | null;
  closed_at: string | null;
  created_at: string;
};

export type Check = {
  id: string;
  frames: number;
  seconds: number;
  most_people: number;
};

export const kinds: Record<Kind, { label: string; short: string; tone: Tone }> =
  {
    no_helmet: { label: "No helmet", short: "helmet", tone: "serious" },
    no_vest: { label: "No safety vest", short: "vest", tone: "warning" },
    near_forklift: {
      label: "Too near to a forklift",
      short: "forklift",
      tone: "danger",
    },
    no_entry: { label: "In a no-entry zone", short: "zone", tone: "danger" },
    too_fast: {
      label: "Forklift too fast",
      short: "too fast",
      tone: "serious",
    },
  };

export const percent = (value: number, digits = 0) =>
  `${(value * 100).toFixed(digits)}%`;

/** 75 -> "1 min", 4000 -> "1.1 h" */
export function duration(seconds: number) {
  if (seconds < 60) return `${Math.round(seconds)} s`;
  return seconds < 3600
    ? `${Math.round(seconds / 60)} min`
    : `${(seconds / 3600).toFixed(1)} h`;
}

/** What a camera checks, in one line. */
export function describeRules(camera: Camera) {
  const zones = camera.zones.length;
  const rules = [
    camera.helmet && "helmet",
    camera.vest && "vest",
    camera.distance > 0 && `${camera.distance} m to forklifts`,
    camera.speed > 0 && `forklifts up to ${camera.speed} km/h`,
    zones > 0 && `${zones} no-entry ${zones === 1 ? "zone" : "zones"}`,
  ].filter(Boolean);
  return rules.length ? rules.join(", ") : "No rules";
}
