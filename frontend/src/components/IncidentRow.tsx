import { Link } from "react-router-dom";
import { formatDateTime } from "../lib/format";
import { kinds, type Incident } from "../lib/safety";
import { Photo } from "./Photo";
import { Badge } from "./ui";

/** One incident in a list, with a small picture. */
export function IncidentRow({ incident }: { incident: Incident }) {
  return (
    <Link
      to={`/app/incidents/${incident.id}`}
      className="flex items-center gap-4 py-3 hover:bg-hover"
    >
      <Photo
        path={`/incidents/${incident.id}/picture`}
        alt=""
        className="aspect-video w-28! shrink-0 rounded-control object-cover"
      />
      <span className="min-w-0">
        <b className="block">{incident.detail}</b>
        <span className="block text-sm text-muted">
          {incident.camera.name}, {formatDateTime(incident.created_at)}
        </span>
        <span className="mt-1 block">
          {incident.closed_at ? (
            <Badge tone="success">Closed</Badge>
          ) : (
            <Badge tone={kinds[incident.kind].tone}>
              {incident.action ? "Waits for the officer" : "Open"}
            </Badge>
          )}
        </span>
      </span>
    </Link>
  );
}
