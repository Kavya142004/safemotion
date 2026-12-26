import type { Floor, Point, Scene } from "../lib/safety";

const FORKLIFT = { width: 1.2, length: 2 }; // metres
const [SIDE, NEAR, FAR] = [4, 3, 8]; // metres around the measured rectangle

const inside = (value: number, low: number, high: number) =>
  Math.min(Math.max(value, low), high);

/** The scene from above, in metres. Only for cameras with a measured floor. */
export function FloorMap({ floor, scene }: { floor: Floor; scene: Scene }) {
  const [left, right] = [-SIDE, floor.width + SIDE];
  const [near, far] = [-NEAR, floor.length + FAR];
  // Far away is up on the map. Things outside of the map are shown at its border.
  const show = ([x, y]: Point): Point => [
    inside(x, left + 0.4, right - 0.4),
    -inside(y, near + 0.4, far - 0.4),
  ];
  const lines = (from: number, to: number) =>
    Array.from({ length: Math.floor(to - from) + 1 }, (_, i) =>
      Math.ceil(from + i),
    );
  return (
    <svg
      viewBox={`${left} ${-far} ${right - left} ${far - near}`}
      className="max-h-96 w-full rounded-control bg-hover"
      role="img"
      aria-label={`Map from above: ${scene.people.filter((p) => p.place).length} people, ${scene.forklifts.filter((f) => f.place).length} forklifts`}
    >
      <g className="stroke-line" strokeWidth={0.03}>
        {lines(left, right).map((x) => (
          <line key={`x${x}`} x1={x} x2={x} y1={-far} y2={-near} />
        ))}
        {lines(near, far).map((y) => (
          <line key={`y${y}`} x1={left} x2={right} y1={-y} y2={-y} />
        ))}
      </g>
      <rect
        x={0}
        y={-floor.length}
        width={floor.width}
        height={floor.length}
        className="fill-accent-soft stroke-accent"
        strokeWidth={0.05}
      />
      {scene.risks.map((risk, i) => {
        const person = risk.person !== null && scene.people[risk.person].place;
        const forklift =
          risk.forklift !== null && scene.forklifts[risk.forklift].place;
        if (!person || !forklift) return null;
        const [[x1, y1], [x2, y2]] = [show(person), show(forklift)];
        return (
          <line
            key={i}
            {...{ x1, y1, x2, y2 }}
            className="stroke-danger"
            strokeWidth={0.12}
            strokeDasharray="0.3 0.2"
          />
        );
      })}
      {scene.forklifts.map((forklift, i) => {
        if (!forklift.place) return null;
        const [x, y] = show(forklift.place);
        return (
          <g key={i}>
            <rect
              x={x - FORKLIFT.width / 2}
              y={y - FORKLIFT.length}
              width={FORKLIFT.width}
              height={FORKLIFT.length}
              rx={0.15}
              fill="#0b5cad"
            />
            <text
              x={x + FORKLIFT.width / 2 + 0.2}
              y={y - 0.8}
              fontSize={0.7}
              className="fill-ink"
            >
              {forklift.speed === null
                ? "Forklift"
                : `${Math.round(forklift.speed)} km/h`}
            </text>
          </g>
        );
      })}
      {scene.people.map((person, i) => {
        if (!person.place || person.driver) return null;
        const [x, y] = show(person.place);
        const danger = scene.risks.some((r) => r.person === i);
        return (
          <g key={i}>
            <circle
              cx={x}
              cy={y}
              r={0.3}
              className={danger ? "fill-danger" : "fill-success"}
              stroke="#fff"
              strokeWidth={0.08}
            />
            <text x={x + 0.45} y={y + 0.25} fontSize={0.7} className="fill-ink">
              {person.number}
            </text>
          </g>
        );
      })}
    </svg>
  );
}
