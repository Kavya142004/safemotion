import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type ChangeEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { FloorEditor } from "../components/FloorEditor";
import { Photo } from "../components/Photo";
import { Zones } from "../components/SceneMarks";
import { ServerStream } from "../components/ServerStream";
import { useToast } from "../components/toast";
import { ZoneEditor } from "../components/ZoneEditor";
import {
  Button,
  buttonClass,
  Card,
  Checkbox,
  cx,
  FormError,
  Input,
  PageHeader,
  QueryState,
} from "../components/ui";
import { api, type Page } from "../lib/api";
import { useAuth } from "../lib/auth";
import {
  describeRules,
  kinds,
  type Camera,
  type Incident,
} from "../lib/safety";

/** Where the feet of the people were. Many points in one place show a problem of the place. */
function IncidentSpots({ camera }: { camera: Camera }) {
  const incidents = useQuery({
    queryKey: ["incidents", "camera", camera.id],
    queryFn: () =>
      api.get<Page<Incident>>(
        `/incidents?camera_id=${camera.id}&page_size=100`,
      ),
    // The server may find new incidents at any time
    refetchInterval: camera.address ? 5_000 : false,
  });
  const items = incidents.data?.items ?? [];
  return (
    <Card title="Where it happened">
      <div className="relative overflow-hidden rounded-control">
        <Photo
          path={`/cameras/${camera.id}/picture`}
          alt="Picture of the camera"
        />
        <Zones zones={camera.zones} />
        {items.map((incident) => (
          <Link
            key={incident.id}
            to={`/app/incidents/${incident.id}`}
            title={incident.detail}
            aria-label={incident.detail}
            className="absolute size-5 -translate-1/2 rounded-full border-2 border-white bg-[#d92d20]/70 hover:bg-[#d92d20]"
            style={{
              left: `${incident.x * 100}%`,
              top: `${incident.y * 100}%`,
            }}
          />
        ))}
      </div>
      <p className="mt-3 text-muted">
        {items.length === 0
          ? "No incidents at this camera."
          : `The last ${items.length} incidents. ${summary(items)}`}
      </p>
    </Card>
  );
}

function summary(items: Incident[]) {
  return Object.entries(kinds)
    .map(([kind, { label }]) => ({
      label,
      count: items.filter((i) => i.kind === kind).length,
    }))
    .filter(({ count }) => count > 0)
    .map(({ label, count }) => `${label}: ${count}`)
    .join(", ");
}

function RulesForm({ camera }: { camera: Camera }) {
  const toast = useToast();
  const navigate = useNavigate();
  const queries = useQueryClient();
  const [form, setForm] = useState(camera);
  const refresh = () => void queries.invalidateQueries();
  const save = useMutation({
    mutationFn: () => api.put(`/cameras/${camera.id}`, form),
    onSuccess: () => {
      toast.success("Rules saved");
      refresh();
    },
  });
  const upload = useMutation({
    mutationFn: (file: Blob) => api.put(`/cameras/${camera.id}/picture`, file),
    onSuccess: refresh,
    onError: toast.error,
  });
  const remove = useMutation({
    mutationFn: () => api.delete(`/cameras/${camera.id}`),
    onSuccess: () => {
      navigate("/app/cameras", { replace: true });
      refresh();
    },
    onError: toast.error,
  });

  function choose(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (file) upload.mutate(file);
    event.target.value = "";
  }
  return (
    <Card title="Rules">
      <form
        className="space-y-5"
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate();
        }}
      >
        <Input
          label="Name of the place"
          required
          minLength={2}
          maxLength={80}
          value={form.name}
          onChange={(event) => setForm({ ...form, name: event.target.value })}
        />
        <Checkbox
          label="Helmet needed"
          checked={form.helmet}
          onChange={(event) =>
            setForm({ ...form, helmet: event.target.checked })
          }
        />
        <Checkbox
          label="Safety vest needed"
          checked={form.vest}
          onChange={(event) => setForm({ ...form, vest: event.target.checked })}
        />
        <Input
          type="number"
          label="Smallest distance to a moving forklift in metres"
          hint={
            form.floor
              ? "0 turns this rule off. Measured on the floor."
              : "0 turns this rule off. Without a measured floor this is only an estimate."
          }
          min={0}
          max={15}
          step={0.5}
          value={form.distance}
          onChange={(event) =>
            setForm({ ...form, distance: Number(event.target.value) })
          }
        />
        <Input
          type="number"
          label="Highest speed of a forklift in km/h"
          hint={
            form.floor
              ? "0 turns this rule off."
              : "Works only with a measured floor. 0 turns this rule off."
          }
          min={0}
          max={40}
          step={1}
          value={form.speed}
          onChange={(event) =>
            setForm({ ...form, speed: Number(event.target.value) })
          }
        />
        <Input
          label="Address of a network camera"
          hint="Then the server watches this camera day and night, without an open browser. The password is never shown again."
          placeholder="rtsp://user:password@192.168.1.20:554/stream1"
          maxLength={300}
          value={form.address ?? ""}
          onChange={(event) =>
            setForm({ ...form, address: event.target.value || null })
          }
        />
        <div>
          <h3 className="mb-2 text-sm font-semibold">Measured floor</h3>
          <FloorEditor
            picture={`/cameras/${camera.id}/picture`}
            floor={form.floor}
            onChange={(floor) => setForm({ ...form, floor })}
          />
        </div>
        <div>
          <div className="mb-2 flex items-center justify-between gap-3">
            <h3 className="text-sm font-semibold">No-entry zones</h3>
            <label
              className={cx(
                buttonClass("secondary", true),
                "has-focus-visible:outline-3 has-focus-visible:outline-focus",
              )}
            >
              New picture
              <input
                type="file"
                accept="image/jpeg,image/png"
                className="sr-only"
                onChange={choose}
              />
            </label>
          </div>
          <ZoneEditor
            picture={`/cameras/${camera.id}/picture`}
            zones={form.zones}
            onChange={(zones) => setForm({ ...form, zones })}
          />
        </div>
        <FormError>{save.error?.message}</FormError>
        <div className="flex flex-wrap justify-between gap-2">
          <Button type="submit" loading={save.isPending}>
            Save rules
          </Button>
          <Button
            variant="danger"
            loading={remove.isPending}
            onClick={() => {
              if (confirm("Delete this camera and all its incidents?"))
                remove.mutate();
            }}
          >
            Delete camera
          </Button>
        </div>
      </form>
    </Card>
  );
}

export function CameraPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const camera = useQuery({
    queryKey: ["cameras", id],
    queryFn: () => api.get<Camera>(`/cameras/${id}`),
  });
  return (
    <QueryState query={camera}>
      {(c) => (
        <>
          <PageHeader title={c.name} subtitle={`Checks ${describeRules(c)}`}>
            <Link to={`/app/watch?camera=${c.id}`} className={buttonClass()}>
              Watch
            </Link>
          </PageHeader>
          <div className="grid items-start gap-5 lg:grid-cols-2 *:min-w-0">
            <div className="space-y-5">
              {c.address && <ServerStream camera={c} />}
              <IncidentSpots camera={c} />
            </div>
            {user?.role !== "supervisor" && <RulesForm key={c.id} camera={c} />}
          </div>
        </>
      )}
    </QueryState>
  );
}
