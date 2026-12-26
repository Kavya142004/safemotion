import { useEffect, useRef, useState } from "react";
import { playAlarm, prepareAlarm } from "./alarm";
import { api, ApiError } from "./api";
import type { Answer, Camera, Check, Incident } from "./safety";

export type Source =
  | { kind: "live" }
  | { kind: "video"; url: string }
  | { kind: "photo"; file: Blob };
type Status = "idle" | "starting" | "running" | "saving";

const PAUSE = 250; // milliseconds between two pictures, so up to 4 per second
const WIDTH = 960;

const wait = (time: number) =>
  new Promise((resolve) => setTimeout(resolve, time));

function takePicture(video: HTMLVideoElement, canvas: HTMLCanvasElement) {
  const scale = Math.min(WIDTH / video.videoWidth, 1);
  canvas.width = Math.round(video.videoWidth * scale);
  canvas.height = Math.round(video.videoHeight * scale);
  canvas.getContext("2d")!.drawImage(video, 0, 0, canvas.width, canvas.height);
  return new Promise<Blob>((resolve, reject) =>
    canvas.toBlob(
      (blob) => (blob ? resolve(blob) : reject(new Error("No picture"))),
      "image/jpeg",
      0.85,
    ),
  );
}

async function openSource(video: HTMLVideoElement, source: Source) {
  if (source.kind === "photo") return;
  if (source.kind === "live") {
    if (!navigator.mediaDevices)
      throw new Error("The camera needs HTTPS or localhost.");
    video.srcObject = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: "environment", width: 1280, height: 720 },
    });
  } else {
    video.srcObject = null;
    video.src = source.url;
  }
  await video.play();
}

function closeSource(video: HTMLVideoElement) {
  video.pause();
  const stream = video.srcObject as MediaStream | null;
  stream?.getTracks().forEach((track) => track.stop());
  video.srcObject = null;
}

function explain(error: unknown) {
  const name = error instanceof DOMException ? error.name : "";
  if (name === "NotAllowedError")
    return "The browser may not use the camera. Allow it in the address bar.";
  if (name === "NotFoundError")
    return "No camera found. You can try the example video.";
  if (name === "NotSupportedError")
    return "The browser cannot play this video. Try an MP4 or WebM file.";
  return error instanceof Error ? error.message : "Something went wrong.";
}

/** Sends one picture after the other to the server while a check is running. */
export function useWatch(sound: boolean, onFinished: (check: Check) => void) {
  const video = useRef<HTMLVideoElement>(null);
  const stopped = useRef(false);
  const alarm = useRef(sound);
  useEffect(() => {
    alarm.current = sound;
  }, [sound]);
  const [status, setStatus] = useState<Status>("idle");
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [offline, setOffline] = useState(false);
  const [error, setError] = useState("");

  const stop = () => {
    stopped.current = true;
  };
  useEffect(() => stop, []); // leaving the page ends the check

  function show(result: Answer) {
    setAnswer(result);
    if (result.incidents.length) {
      setIncidents((list) => [...result.incidents, ...list]);
      if (alarm.current) playAlarm();
    }
  }

  async function start(camera: Camera, source: Source) {
    const element = video.current!;
    let check: Check | null = null;
    stopped.current = false;
    prepareAlarm();
    setError("");
    setAnswer(null);
    setIncidents([]);
    setStatus("starting");
    try {
      await openSource(element, source);
      check = await api.post<Check>("/checks", {
        camera_id: camera.id,
        source: source.kind,
      });
      setStatus("running");
      if (source.kind === "photo")
        show(
          await api.post<Answer>(
            `/checks/${check.id}/frames?seconds=0`,
            source.file,
          ),
        );
      else await watch(element, source.kind === "live", check.id);
    } catch (problem) {
      setError(explain(problem));
    } finally {
      closeSource(element);
    }
    if (check) {
      setStatus("saving");
      const saved = await api
        .post<Check>(`/checks/${check.id}/stop`)
        .catch(() => null);
      if (saved) onFinished(saved);
    }
    setStatus("idle");
  }

  async function watch(element: HTMLVideoElement, live: boolean, id: string) {
    const canvas = document.createElement("canvas");
    const begin = performance.now();
    while (!stopped.current && !element.ended) {
      const now = performance.now();
      const seconds = live ? (now - begin) / 1000 : element.currentTime;
      try {
        const picture = await takePicture(element, canvas);
        show(
          await api.post<Answer>(
            `/checks/${id}/frames?seconds=${seconds.toFixed(2)}`,
            picture,
          ),
        );
        setOffline(false);
      } catch (problem) {
        // Without a connection we try again. All other errors end the check.
        if (!(problem instanceof ApiError) || problem.status !== 0)
          throw problem;
        setOffline(true);
        await wait(1000);
      }
      await wait(Math.max(PAUSE - (performance.now() - now), 0));
    }
  }

  return { video, status, answer, incidents, offline, error, start, stop };
}
