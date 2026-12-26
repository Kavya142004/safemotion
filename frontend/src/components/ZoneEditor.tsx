import { Trash2 } from "lucide-react";
import { useState } from "react";
import type { Point, Zone } from "../lib/safety";
import { PointPicker } from "./PointPicker";
import { Zones } from "./SceneMarks";
import { Button, Input } from "./ui";

type Props = {
  picture: string; // path of the picture of this camera
  zones: Zone[];
  onChange: (zones: Zone[]) => void;
};
/** Draw a zone with clicks, or with the arrow keys and Enter. */
export function ZoneEditor({ picture, zones, onChange }: Props) {
  const [points, setPoints] = useState<Point[]>([]);
  const [name, setName] = useState("");

  function finish() {
    onChange([...zones, { name: name.trim() || "Zone", points }]);
    setPoints([]);
    setName("");
  }

  return (
    <div>
      <PointPicker
        picture={picture}
        label="Picture of the camera. Set the corners of a zone."
        points={points}
        onAdd={(point) => setPoints([...points, point])}
      >
        <Zones zones={zones} />
        {points.length > 1 && <Zones zones={[{ name: "new", points }]} />}
      </PointPicker>
      {points.length > 0 ? (
        <div className="mt-3 flex flex-wrap items-end gap-2">
          <Input
            label="Name of the new zone"
            value={name}
            maxLength={40}
            onChange={(event) => setName(event.target.value)}
            onKeyDown={(event) => {
              if (event.key !== "Enter") return;
              event.preventDefault(); // do not send the form around the editor
              if (points.length > 2) finish();
            }}
          />
          <Button disabled={points.length < 3} onClick={finish}>
            Add zone
          </Button>
          <Button variant="secondary" onClick={() => setPoints([])}>
            Start again
          </Button>
        </div>
      ) : (
        <p className="mt-3 text-muted">
          Click three or more corners on the floor to draw a no-entry zone.
        </p>
      )}
      <ul className="mt-3 divide-y divide-line">
        {zones.map((zone, i) => (
          <li key={i} className="flex items-center justify-between py-1.5">
            <b>{zone.name}</b>
            <Button
              small
              variant="secondary"
              aria-label={`Delete zone ${zone.name}`}
              onClick={() => onChange(zones.filter((_, j) => j !== i))}
            >
              <Trash2 className="size-4" aria-hidden />
            </Button>
          </li>
        ))}
      </ul>
    </div>
  );
}
