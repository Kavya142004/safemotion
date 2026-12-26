import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import type { Camera, Stream } from "../lib/safety";
import { FloorMap } from "./FloorMap";
import { SceneMarks, Zones } from "./SceneMarks";
import { Badge, Card, type Tone } from "./ui";

const states: Record<Stream["state"], { text: string; tone: Tone }> = {
  connecting: { text: "Connecting", tone: "neutral" },
  running: { text: "Watched by the server", tone: "success" },
  lost: { text: "No picture, trying again", tone: "danger" },
};

/** The newest picture of a network camera. The server checks it even when this page is closed. */
export function ServerStream({ camera }: { camera: Camera }) {
  const { data } = useQuery({
    queryKey: ["cameras", camera.id, "live"],
    queryFn: () => api.get<Stream>(`/cameras/${camera.id}/live`),
    refetchInterval: 700,
    retry: false,
  });
  const state = states[data?.state ?? "connecting"];
  return (
    <Card title="Live" action={<Badge tone={state.tone}>{state.text}</Badge>}>
      {data?.answer ? (
        <div className="space-y-4">
          <div className="relative overflow-hidden rounded-control">
            <img
              src={data.picture}
              alt="Newest picture of the camera, faces are hidden"
              className="block w-full"
            />
            <Zones zones={camera.zones} />
            <SceneMarks scene={data.answer} />
          </div>
          {camera.floor && (
            <FloorMap floor={camera.floor} scene={data.answer} />
          )}
        </div>
      ) : (
        <p className="text-muted">
          The first picture comes some seconds after the address was saved.
        </p>
      )}
    </Card>
  );
}
