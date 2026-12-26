import { useState } from "react";
import { gridLines, sortCorners } from "../lib/floor";
import type { Floor, Point } from "../lib/safety";
import { PointPicker } from "./PointPicker";
import { Button, Input } from "./ui";

type Props = {
  picture: string;
  floor: Floor | null;
  onChange: (floor: Floor | null) => void;
};

/** Green lines, one for each metre. They should lie flat on the floor. */
export function FloorGrid({ floor }: { floor: Floor }) {
  return (
    <svg
      viewBox="0 0 1 1"
      preserveAspectRatio="none"
      className="pointer-events-none absolute inset-0 size-full"
      role="img"
      aria-label={`Measured floor, ${floor.width} x ${floor.length} metres`}
    >
      {gridLines(floor).map(([a, b], i) => (
        <line
          key={i}
          x1={a[0]}
          y1={a[1]}
          x2={b[0]}
          y2={b[1]}
          stroke="#d3f015"
          strokeWidth={2}
          vectorEffect="non-scaling-stroke"
        />
      ))}
    </svg>
  );
}

/** Four corners of a rectangle on the floor and its real size. */
export function FloorEditor({ picture, floor, onChange }: Props) {
  const [points, setPoints] = useState<Point[]>([]);
  const [size, setSize] = useState({ width: "", length: "" });
  const [width, length] = [Number(size.width), Number(size.length)];
  const ready = points.length === 4 && width > 0.2 && length > 0.2;
  const shown = ready
    ? { points: sortCorners(points), width, length }
    : points.length === 0 && floor;

  function finish() {
    onChange({ points: sortCorners(points), width, length });
    setPoints([]);
    setSize({ width: "", length: "" });
  }

  return (
    <div>
      <PointPicker
        picture={picture}
        label="Picture of the camera. Set the four corners of a rectangle on the floor."
        points={points}
        onAdd={(point) => points.length < 4 && setPoints([...points, point])}
      >
        {shown && <FloorGrid floor={shown} />}
      </PointPicker>
      {points.length > 0 ? (
        <div className="mt-3 flex flex-wrap items-end gap-2">
          {(
            [
              ["width", "Width in metres"],
              ["length", "Length away from the camera"],
            ] as const
          ).map(([key, label]) => (
            <Input
              key={key}
              type="number"
              label={label}
              min={0.3}
              max={50}
              step="any"
              value={size[key]}
              onChange={(event) =>
                setSize({ ...size, [key]: event.target.value })
              }
            />
          ))}
          <Button disabled={!ready} onClick={finish}>
            Use this floor
          </Button>
          <Button variant="secondary" onClick={() => setPoints([])}>
            Start again
          </Button>
        </div>
      ) : (
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
          <p className="max-w-prose text-muted">
            {floor
              ? `Measured with a rectangle of ${floor.width} x ${floor.length} m. One square is one metre.`
              : "Click the four corners of something with a known size, for example a parking area or a dock plate. Then distances are measured and not estimated, and the speed of forklifts is known."}
          </p>
          {floor && (
            <Button small variant="secondary" onClick={() => onChange(null)}>
              Remove
            </Button>
          )}
        </div>
      )}
    </div>
  );
}
