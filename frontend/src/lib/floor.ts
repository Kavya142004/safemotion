import type { Floor, Point } from "./safety";

/**
 * Corners in the order near left, near right, far right, far left.
 * Near to the camera means low in the picture.
 */
export function sortCorners(points: Point[]): Point[] {
  const byHeight = [...points].sort((a, b) => b[1] - a[1]);
  const [nearLeft, nearRight] = byHeight
    .slice(0, 2)
    .sort((a, b) => a[0] - b[0]);
  const [farLeft, farRight] = byHeight.slice(2).sort((a, b) => a[0] - b[0]);
  return [nearLeft, nearRight, farRight, farLeft];
}

/**
 * From metres on the floor to the picture. This is the same perspective transformation as in
 * backend/app/services/floor.py, but in the other direction.
 */
export function floorToPicture({ points, width, length }: Floor) {
  const [[x0, y0], [x1, y1], [x2, y2], [x3, y3]] = points;
  const [ax, ay, bx, by] = [x1 - x2, y1 - y2, x3 - x2, y3 - y2];
  const [sx, sy] = [x0 - x1 + x2 - x3, y0 - y1 + y2 - y3];
  const size = ax * by - bx * ay;
  const g = (sx * by - bx * sy) / size;
  const h = (ax * sy - sx * ay) / size;
  return (right: number, away: number): Point => {
    const [u, v] = [right / width, away / length];
    const scale = g * u + h * v + 1;
    return [
      ((x1 - x0 + g * x1) * u + (x3 - x0 + h * x3) * v + x0) / scale,
      ((y1 - y0 + g * y1) * u + (y3 - y0 + h * y3) * v + y0) / scale,
    ];
  };
}

/** A line for each metre inside the measured rectangle, so mistakes are easy to see. */
export function gridLines(floor: Floor): [Point, Point][] {
  const see = floorToPicture(floor);
  const steps = (size: number) => [
    ...Array.from({ length: Math.ceil(size) }, (_, i) => i),
    size,
  ];
  return [
    ...steps(floor.width).map((x): [Point, Point] => [
      see(x, 0),
      see(x, floor.length),
    ]),
    ...steps(floor.length).map((y): [Point, Point] => [
      see(0, y),
      see(floor.width, y),
    ]),
  ];
}
