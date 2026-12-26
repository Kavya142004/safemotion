import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Photo } from "../components/Photo";
import { useToast } from "../components/toast";
import {
  Badge,
  Button,
  Card,
  PageHeader,
  QueryState,
  Textarea,
} from "../components/ui";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { formatDateTime } from "../lib/format";
import { kinds, type Incident, type Kind } from "../lib/safety";

const advice: Record<Kind, string> = {
  no_helmet:
    "Stop the work of this person until the helmet is on. Are there enough helmets at the entrance?",
  no_vest:
    "Give out a vest. Forklift drivers see people without a vest much later.",
  near_forklift:
    "Stop the forklift and talk to both people. Can the footpath be separated from the driving lane?",
  no_entry:
    "Bring the person out of the zone. Is the zone marked on the floor or with a barrier?",
  too_fast:
    "Talk to the driver. Is the speed limit shown at the entrance, and can the forklift be limited?",
};

function Details({ incident }: { incident: Incident }) {
  const { user } = useAuth();
  const toast = useToast();
  const queries = useQueryClient();
  const [text, setText] = useState(incident.action ?? "");
  const done = (message: string) => ({
    onSuccess: () => {
      toast.success(message);
      void queries.invalidateQueries();
    },
    onError: toast.error,
  });
  const save = useMutation({
    mutationFn: () =>
      api.put(`/incidents/${incident.id}/action`, { action: text }),
    ...done("Saved"),
  });
  const close = useMutation({
    mutationFn: () => api.post(`/incidents/${incident.id}/close`),
    ...done("Incident closed"),
  });
  const saved = incident.action === text;

  return (
    <>
      <PageHeader
        title={incident.detail}
        subtitle={
          <>
            <Link
              to={`/app/cameras/${incident.camera.id}`}
              className="underline"
            >
              {incident.camera.name}
            </Link>
            , {formatDateTime(incident.created_at)}
          </>
        }
      >
        {incident.closed_at ? (
          <Badge tone="success">
            Closed on {formatDateTime(incident.closed_at)}
          </Badge>
        ) : (
          <Badge tone={kinds[incident.kind].tone}>
            {kinds[incident.kind].label}
          </Badge>
        )}
      </PageHeader>
      <div className="grid items-start gap-5 lg:grid-cols-[1.7fr_1fr] *:min-w-0">
        <figure>
          <Photo
            path={`/incidents/${incident.id}/picture`}
            alt={incident.detail}
            className="rounded-card"
          />
          <figcaption className="mt-2 text-sm text-muted">
            Faces are hidden before the picture is saved.
          </figcaption>
        </figure>
        <Card title="What was done?">
          {incident.closed_at ? (
            <p>{incident.action}</p>
          ) : (
            <form
              className="space-y-4"
              onSubmit={(event) => {
                event.preventDefault();
                save.mutate();
              }}
            >
              <p className="text-muted">{advice[incident.kind]}</p>
              <Textarea
                label="Action"
                required
                minLength={5}
                maxLength={500}
                value={text}
                onChange={(event) => setText(event.target.value)}
              />
              <div className="flex flex-wrap gap-2">
                <Button type="submit" loading={save.isPending} disabled={saved}>
                  Save
                </Button>
                {user?.role !== "supervisor" && (
                  <Button
                    variant="secondary"
                    loading={close.isPending}
                    disabled={!incident.action || !saved}
                    onClick={() => close.mutate()}
                  >
                    Close the incident
                  </Button>
                )}
              </div>
              {user?.role === "supervisor" && (
                <p className="text-sm text-muted">
                  A safety officer checks the action and closes the incident.
                </p>
              )}
            </form>
          )}
        </Card>
      </div>
    </>
  );
}

export function IncidentPage() {
  const { id } = useParams();
  const incident = useQuery({
    queryKey: ["incidents", id],
    queryFn: () => api.get<Incident>(`/incidents/${id}`),
  });
  return (
    <QueryState query={incident}>{(i) => <Details incident={i} />}</QueryState>
  );
}
