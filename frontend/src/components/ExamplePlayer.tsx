import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import type { Kind, Scene, Zone } from "../lib/safety";
import { SceneMarks, Zones } from "./SceneMarks";

type Moment = Scene & { time: number; new: Kind[] };
type Example = { zones: Zone[]; moments: Moment[] };

/** The example video with saved answers of the real networks (backend/ml/prepare_demo.py). */
export function ExamplePlayer() {
  const video = useRef<HTMLVideoElement>(null);
  const [time, setTime] = useState(0);
  const { data } = useQuery({
    queryKey: ["example"],
    queryFn: async (): Promise<Example> =>
      (await fetch("/example.json")).json(),
    staleTime: Infinity,
  });
  useEffect(() => {
    if (!matchMedia("(prefers-reduced-motion: reduce)").matches)
      video.current?.play().catch(() => undefined); // the browser may forbid it, then it stays a picture
    const timer = setInterval(
      () => setTime(video.current?.currentTime ?? 0),
      80,
    );
    return () => clearInterval(timer);
  }, []);
  const moment = data?.moments.findLast((m) => m.time <= time + 0.05);

  return (
    <div className="relative aspect-video w-full overflow-hidden rounded-card bg-[#181b15]">
      <video
        ref={video}
        src="/example.webm"
        poster="/example.jpg"
        muted
        loop
        playsInline
        controls={false}
        className="size-full"
        aria-label="Example: a loading dock with workers and a forklift"
        onClick={({ currentTarget: v }) => (v.paused ? v.play() : v.pause())}
      />
      {data && <Zones zones={data.zones} />}
      {moment && <SceneMarks scene={moment} />}
    </div>
  );
}
