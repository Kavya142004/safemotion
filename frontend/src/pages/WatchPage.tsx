import { useQuery, useQueryClient } from "@tanstack/react-query";
import { HardHat, Shirt, Square, Truck, Users } from "lucide-react";
import { useEffect, useState, type ChangeEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { FloorMap } from "../components/FloorMap";
import { IncidentRow } from "../components/IncidentRow";
import { SceneMarks, Zones } from "../components/SceneMarks";
import { useToast } from "../components/toast";
import {
  Button,
  buttonClass,
  Card,
  Checkbox,
  cx,
  EmptyState,
  FormError,
  PageHeader,
  QueryState,
  Select,
} from "../components/ui";
import { api } from "../lib/api";
import {
  describeRules,
  duration,
  type Answer,
  type Camera,
  type Person,
} from "../lib/safety";
import { useWatch, type Source } from "../lib/useWatch";

const mark = (value: boolean | null) =>
  value === null ? "too far away" : value ? "yes" : "missing";

function PeopleList({ answer }: { answer: Answer | null }) {
  if (!answer || answer.people.length === 0)
    return <p className="text-muted">Nobody in the picture.</p>;
  const gear = (person: Person) =>
    [
      ["Helmet", person.helmet, HardHat],
      ["Vest", person.vest, Shirt],
    ] as const;
  return (
    <ul className="divide-y divide-line">
      {answer.people.slice(0, 8).map((person) => (
        <li
          key={person.number}
          className="flex flex-wrap items-center gap-x-4 gap-y-1 py-2"
        >
          <b className="w-20 tabular-nums">Person {person.number}</b>
          {person.driver ? (
            <span className="flex items-center gap-1.5">
              <Truck className="size-4" aria-hidden /> drives a forklift
            </span>
          ) : (
            gear(person).map(([name, value, Icon]) => (
              <span
                key={name}
                className={cx(
                  "flex items-center gap-1.5 text-sm",
                  value === false && "font-semibold text-danger-ink",
                  value === null && "text-muted",
                )}
              >
                <Icon className="size-4" aria-hidden /> {name} {mark(value)}
              </span>
            ))
          )}
        </li>
      ))}
    </ul>
  );
}

const count = (number: number, one: string, more: string) =>
  `${number} ${number === 1 ? one : more}`;

function Watch({ cameras }: { cameras: Camera[] }) {
  const toast = useToast();
  const queries = useQueryClient();
  const [params, setParams] = useSearchParams();
  const camera =
    cameras.find((c) => c.id === params.get("camera")) ?? cameras[0];
  const [photo, setPhoto] = useState("");
  const [shape, setShape] = useState(16 / 9);
  const [sound, setSound] = useState(true);
  const watch = useWatch(sound, (check) => {
    void queries.invalidateQueries();
    toast.success(
      `${check.frames} ${check.frames === 1 ? "picture" : "pictures"} checked, ${duration(check.seconds)}`,
    );
  });
  const { answer, status } = watch;
  const idle = status === "idle";
  useEffect(() => () => URL.revokeObjectURL(photo), [photo]);

  function start(source: Source) {
    setPhoto(source.kind === "photo" ? URL.createObjectURL(source.file) : "");
    void watch.start(camera, source);
  }
  function openFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    if (file.type.startsWith("image/")) start({ kind: "photo", file });
    else start({ kind: "video", url: URL.createObjectURL(file) });
  }

  return (
    <div className="grid items-start gap-5 xl:grid-cols-[1.9fr_1fr] *:min-w-0">
      <div>
        <div
          className="relative mx-auto max-h-[68dvh] overflow-hidden rounded-card bg-[#11140f]"
          style={{ aspectRatio: shape, maxWidth: `calc(68dvh * ${shape})` }}
        >
          <video
            ref={watch.video}
            muted
            playsInline
            className={cx("size-full", photo && "hidden")}
            onLoadedMetadata={({ currentTarget: v }) =>
              setShape(v.videoWidth / v.videoHeight)
            }
          />
          {photo && (
            <img
              src={photo}
              alt="Photo to check"
              className="size-full"
              onLoad={({ currentTarget: i }) =>
                setShape(i.naturalWidth / i.naturalHeight)
              }
            />
          )}
          {(answer || !idle) && <Zones zones={camera.zones} />}
          {answer && <SceneMarks scene={answer} />}
          {idle && !answer && (
            <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 p-4 text-center text-[#f3f5ee]">
              <p className="text-lg font-semibold">
                Choose what SafeMotion should watch
              </p>
              <Button
                onClick={() => start({ kind: "video", url: "/example.webm" })}
              >
                Play the example video
              </Button>
            </div>
          )}
        </div>
        <div className="mt-4 flex flex-wrap items-end gap-2">
          <Select
            label="Rules of the camera"
            value={camera.id}
            disabled={!idle}
            onChange={(event) =>
              setParams({ camera: event.target.value }, { replace: true })
            }
            options={cameras.map((c) => ({ value: c.id, label: c.name }))}
          />
          {idle ? (
            <>
              <Button onClick={() => start({ kind: "live" })}>
                Use this camera
              </Button>
              <label
                className={cx(
                  buttonClass("secondary"),
                  "has-focus-visible:outline-3 has-focus-visible:outline-focus",
                )}
              >
                Open a photo or video
                <input
                  type="file"
                  accept="image/jpeg,image/png,video/*"
                  className="sr-only"
                  onChange={openFile}
                />
              </label>
              {answer && (
                <Button
                  variant="secondary"
                  onClick={() => start({ kind: "video", url: "/example.webm" })}
                >
                  Example video
                </Button>
              )}
            </>
          ) : (
            <Button variant="danger" onClick={watch.stop}>
              <Square className="size-4" aria-hidden /> Stop
            </Button>
          )}
        </div>
        <div className="mt-3">
          <Checkbox
            label="Sound at a new incident"
            checked={sound}
            onChange={(event) => setSound(event.target.checked)}
          />
        </div>
        <p className="mt-3 text-sm text-muted">
          Checks {describeRules(camera)}. Pictures stay in memory. Only the
          picture of an incident is saved, with hidden faces.
        </p>
        <div className="mt-3 empty:hidden">
          <FormError>
            {watch.offline
              ? "No connection to the server. Trying again."
              : watch.error}
          </FormError>
        </div>
      </div>
      <div className="space-y-5">
        <Card
          title={
            <span className="flex items-center gap-2">
              <Users className="size-4" aria-hidden />
              {count(answer?.people.length ?? 0, "person", "people")},{" "}
              {count(answer?.forklifts.length ?? 0, "forklift", "forklifts")}
            </span>
          }
          action={
            answer && (
              <span className="text-sm text-muted tabular-nums">
                {answer.milliseconds} ms
              </span>
            )
          }
        >
          <PeopleList answer={answer} />
        </Card>
        {answer && camera.floor && (
          <Card title="From above">
            <FloorMap floor={camera.floor} scene={answer} />
          </Card>
        )}
        <Card title="New incidents">
          {watch.incidents.length === 0 ? (
            <p className="text-muted">
              A risk is an incident when it lasts for 1.5 seconds.
            </p>
          ) : (
            <ul className="-my-2 divide-y divide-line" aria-live="polite">
              {watch.incidents.map((incident) => (
                <li key={incident.id}>
                  <IncidentRow incident={incident} />
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </div>
  );
}

export function WatchPage() {
  const cameras = useQuery({
    queryKey: ["cameras"],
    queryFn: () => api.get<Camera[]>("/cameras"),
  });
  return (
    <>
      <PageHeader title="Watch" />
      <QueryState query={cameras}>
        {(list) =>
          list.length ? (
            <Watch cameras={list} />
          ) : (
            <Card>
              <EmptyState
                title="No camera yet"
                action={
                  <Link to="/app/cameras" className={buttonClass()}>
                    Cameras and rules
                  </Link>
                }
              >
                A safety officer adds the first camera and its rules.
              </EmptyState>
            </Card>
          )
        }
      </QueryState>
    </>
  );
}
