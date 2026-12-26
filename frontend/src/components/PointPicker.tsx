import {
  useState,
  type KeyboardEvent,
  type MouseEvent,
  type ReactNode,
} from "react";
import type { Point } from "../lib/safety";
import { Photo } from "./Photo";

type Props = {
  picture: string; // path of the picture of the camera
  label: string; // for screen readers
  points: Point[];
  onAdd: (point: Point) => void;
  children?: ReactNode; // lines and areas on top of the picture
};
const round = (value: number) =>
  Math.min(Math.max(Math.round(value * 1000) / 1000, 0), 1);
const arrows: Record<string, Point> = {
  ArrowLeft: [-0.02, 0],
  ArrowRight: [0.02, 0],
  ArrowUp: [0, -0.02],
  ArrowDown: [0, 0.02],
};

/** Set points on the picture of a camera with clicks, or with the arrow keys and Enter. */
export function PointPicker({
  picture,
  label,
  points,
  onAdd,
  children,
}: Props) {
  const [cursor, setCursor] = useState<Point | null>(null);

  function click(event: MouseEvent<HTMLDivElement>) {
    const area = event.currentTarget.getBoundingClientRect();
    onAdd([
      round((event.clientX - area.left) / area.width),
      round((event.clientY - area.top) / area.height),
    ]);
  }

  function press(event: KeyboardEvent) {
    const [x, y] = cursor ?? [0.5, 0.5];
    if (event.key === "Enter") onAdd([x, y]);
    else if (arrows[event.key]) {
      const [right, down] = arrows[event.key];
      setCursor([round(x + right), round(y + down)]);
    } else return;
    event.preventDefault();
  }

  return (
    <div
      className="relative cursor-crosshair overflow-hidden rounded-card"
      onClick={click}
      onKeyDown={press}
      tabIndex={0}
      role="application"
      aria-label={`${label} Click, or use the arrow keys and Enter.`}
    >
      <Photo path={picture} alt="" />
      {children}
      {[...points, ...(cursor ? [cursor] : [])].map(([x, y], i) => (
        <span
          key={i}
          className="pointer-events-none absolute size-3 -translate-1/2 rounded-full border-2 border-white bg-[#d92d20]"
          style={{ left: `${x * 100}%`, top: `${y * 100}%` }}
        />
      ))}
    </div>
  );
}
