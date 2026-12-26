import { kinds, type Box, type Scene, type Zone } from "../lib/safety";
import { cx } from "./ui";

const place = ([left, top, right, bottom]: Box) => ({
  left: `${left * 100}%`,
  top: `${top * 100}%`,
  width: `${(right - left) * 100}%`,
  height: `${(bottom - top) * 100}%`,
});

/** No-entry zones as striped areas. They lie on top of a picture of any size. */
export function Zones({ zones }: { zones: Zone[] }) {
  return (
    <svg
      viewBox="0 0 1 1"
      preserveAspectRatio="none"
      className="pointer-events-none absolute inset-0 size-full"
      role="img"
      aria-label={`No-entry zones: ${zones.map((z) => z.name).join(", ") || "none"}`}
    >
      {zones.map((zone, i) => (
        <polygon
          key={i}
          points={zone.points.map((p) => p.join(",")).join(" ")}
          fill="#d92d2040"
          stroke="#ff5a4d"
          strokeWidth={2}
          strokeDasharray="8 5"
          vectorEffect="non-scaling-stroke"
        />
      ))}
    </svg>
  );
}

/** Boxes around people and forklifts. Red means a risk, and the label says which one. */
export function SceneMarks({ scene }: { scene: Scene }) {
  return (
    <div className="pointer-events-none absolute inset-0 overflow-hidden">
      {scene.forklifts.map(({ box, speed }, i) => {
        const tooFast = scene.risks.some(
          (r) => r.person === null && r.forklift === i,
        );
        return (
          <div
            key={`f${i}`}
            className={cx(
              "absolute",
              tooFast
                ? "border-3 border-[#ff4b3e]"
                : "border-2 border-[#4aa3ff]",
            )}
            style={place(box)}
          >
            <Label color={tooFast ? "bg-[#b3261e]" : "bg-[#0b5cad]"}>
              {speed === null
                ? "Forklift"
                : `Forklift ${Math.round(speed)} km/h`}
            </Label>
          </div>
        );
      })}
      {scene.people.map((person, i) => {
        const risks = scene.risks.filter((r) => r.person === i);
        return (
          <div
            key={`p${i}`}
            className={cx(
              "absolute",
              risks.length
                ? "border-3 border-[#ff4b3e]"
                : "border-2 border-[#d3f015]",
            )}
            style={place(person.box)}
          >
            {risks.length > 0 && (
              <Label color="bg-[#b3261e]">
                {risks
                  .map((r) =>
                    r.kind.startsWith("no_") && r.kind !== "no_entry"
                      ? `no ${kinds[r.kind].short}`
                      : kinds[r.kind].short,
                  )
                  .join(", ")}
              </Label>
            )}
          </div>
        );
      })}
    </div>
  );
}

function Label({ color, children }: { color: string; children: string }) {
  return (
    <span
      className={cx(
        "absolute top-0 left-0 px-1.5 py-0.5 text-xs leading-tight font-semibold whitespace-nowrap text-white sm:text-[13px]",
        color,
      )}
    >
      {children}
    </span>
  );
}
