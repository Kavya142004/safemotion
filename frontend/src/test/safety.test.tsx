import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, expect, test, vi } from "vitest";
import { FloorEditor } from "../components/FloorEditor";
import { FloorMap } from "../components/FloorMap";
import { HourChart } from "../components/HourChart";
import { SceneMarks } from "../components/SceneMarks";
import { ServerStream } from "../components/ServerStream";
import { ToastProvider } from "../components/toast";
import { ZoneEditor } from "../components/ZoneEditor";
import { api } from "../lib/api";
import { floorToPicture, gridLines, sortCorners } from "../lib/floor";
import {
  describeRules,
  duration,
  type Camera,
  type Floor,
  type Person,
} from "../lib/safety";
import { WatchPage } from "../pages/WatchPage";

const camera: Camera = {
  id: "c1",
  name: "Loading dock",
  helmet: true,
  vest: false,
  distance: 3,
  speed: 0,
  floor: null,
  address: null,
  zones: [],
  created_at: "2026-12-01T10:00:00Z",
};
const person: Person = {
  box: [0.1, 0.2, 0.2, 0.8],
  helmet: false,
  vest: true,
  driver: false,
  number: 7,
  place: null,
};

beforeEach(() => {
  vi.restoreAllMocks();
  URL.createObjectURL = vi.fn(() => "blob:picture");
  URL.revokeObjectURL = vi.fn();
  HTMLMediaElement.prototype.pause = vi.fn();
  vi.spyOn(api, "blob").mockResolvedValue(new Blob());
});

function show(element: React.ReactNode) {
  return render(
    <QueryClientProvider client={new QueryClient()}>
      <ToastProvider>
        <MemoryRouter>{element}</MemoryRouter>
      </ToastProvider>
    </QueryClientProvider>,
  );
}

test("describes the rules of a camera", () => {
  expect(describeRules(camera)).toBe("helmet, 3 m to forklifts");
  const zone = { name: "Press", points: [] };
  expect(describeRules({ ...camera, distance: 0, zones: [zone] })).toBe(
    "helmet, 1 no-entry zone",
  );
  expect(describeRules({ ...camera, helmet: false, distance: 0 })).toBe(
    "No rules",
  );
  expect([duration(12), duration(300), duration(5400)]).toEqual([
    "12 s",
    "5 min",
    "1.5 h",
  ]);
});

test("only people with a risk get a label", () => {
  show(
    <SceneMarks
      scene={{
        people: [person, { ...person, number: 8 }],
        forklifts: [
          { box: [0.5, 0.2, 0.9, 0.8], speed: null, place: null },
          { box: [0.1, 0.2, 0.3, 0.8], speed: 11.7, place: [1, 2] },
        ],
        risks: [
          { person: null, kind: "too_fast", detail: "", forklift: 1 },
          { person: 0, kind: "no_helmet", detail: "", forklift: null },
          { person: 0, kind: "near_forklift", detail: "", forklift: 0 },
        ],
      }}
    />,
  );
  expect(screen.getByText("no helmet, forklift")).toBeInTheDocument();
  expect(screen.getByText("Forklift")).toBeInTheDocument();
  expect(screen.getByText("Forklift 12 km/h")).toBeInTheDocument();
  expect(screen.queryByText("no helmet")).toBeNull();
});

test("a zone needs three corners, the keyboard works too", async () => {
  const onChange = vi.fn();
  show(
    <ZoneEditor picture="/cameras/c1/picture" zones={[]} onChange={onChange} />,
  );
  const area = screen.getByRole("application");
  fireEvent.keyDown(area, { key: "Enter" });
  fireEvent.keyDown(area, { key: "ArrowRight" });
  fireEvent.keyDown(area, { key: "Enter" });
  expect(screen.getByRole("button", { name: "Add zone" })).toBeDisabled();
  fireEvent.keyDown(area, { key: "ArrowDown" });
  fireEvent.keyDown(area, { key: "Enter" });
  fireEvent.change(screen.getByLabelText("Name of the new zone"), {
    target: { value: "Press" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Add zone" }));
  expect(onChange).toHaveBeenCalledWith([
    {
      name: "Press",
      points: [
        [0.5, 0.5],
        [0.52, 0.5],
        [0.52, 0.52],
      ],
    },
  ]);
});

test("the hour with most incidents has a number", () => {
  show(<HourChart hours={{ "14": 5, "9": 2 }} />);
  expect(screen.getByTitle("14:00, 5 incidents")).toHaveTextContent("5");
  expect(screen.getByTitle("3:00, 0 incidents")).toBeInTheDocument();
});

test("checks a photo and shows the incident", async () => {
  const incident = {
    id: "i1",
    camera,
    kind: "no_helmet",
    detail: "Person without a helmet",
    x: 0.1,
    y: 0.8,
    action: null,
    closed_at: null,
    created_at: "2026-12-01T10:00:00Z",
  };
  vi.spyOn(api, "get").mockResolvedValue([camera]);
  const post = vi.spyOn(api, "post").mockImplementation(async (path) => {
    if (path === "/checks") return { id: "k1" } as never;
    if (path.includes("/frames"))
      return {
        people: [person],
        forklifts: [],
        risks: [{ person: 0, kind: "no_helmet", detail: "", forklift: null }],
        incidents: [incident],
        milliseconds: 80,
      } as never;
    return { id: "k1", frames: 1, seconds: 0, most_people: 1 } as never;
  });
  show(<WatchPage />);
  const file = new File(["x"], "site.jpg", { type: "image/jpeg" });
  fireEvent.change(await screen.findByLabelText("Open a photo or video"), {
    target: { files: [file] },
  });
  expect(
    await screen.findByText("Person without a helmet"),
  ).toBeInTheDocument();
  expect(screen.getByText("Person 7")).toBeInTheDocument();
  expect(screen.getByText("Helmet missing")).toBeInTheDocument();
  await waitFor(() => expect(post).toHaveBeenCalledWith("/checks/k1/stop"));
});

const floor: Floor = {
  points: [
    [0.2, 0.9],
    [0.8, 0.9],
    [0.65, 0.5],
    [0.35, 0.5],
  ],
  width: 3,
  length: 5,
};

test("the floor is drawn with the right perspective", () => {
  const see = floorToPicture(floor);
  const corners = [see(0, 0), see(3, 0), see(3, 5), see(0, 5)];
  corners.forEach(([x, y], i) => {
    expect(x).toBeCloseTo(floor.points[i][0]);
    expect(y).toBeCloseTo(floor.points[i][1]);
  });
  const [, middle] = see(1.5, 2.5);
  expect(middle).toBeLessThan(0.7); // the far half looks smaller than the near half
  expect(gridLines(floor)).toHaveLength(4 + 6);
  const [a, b, c, d] = floor.points;
  expect(sortCorners([c, a, d, b])).toEqual(floor.points);
});

test("measures the floor with four corners in any order", () => {
  const onChange = vi.fn();
  show(<FloorEditor picture="/x" floor={null} onChange={onChange} />);
  const area = screen.getByRole("application");
  area.getBoundingClientRect = () =>
    ({ left: 0, top: 0, width: 1000, height: 1000 }) as DOMRect;
  for (const [x, y] of [...floor.points].reverse())
    fireEvent.click(area, { clientX: x * 1000, clientY: y * 1000 });
  const done = screen.getByRole("button", { name: "Use this floor" });
  expect(done).toBeDisabled();
  fireEvent.change(screen.getByLabelText("Width in metres"), {
    target: { value: "3" },
  });
  fireEvent.change(screen.getByLabelText("Length away from the camera"), {
    target: { value: "5" },
  });
  fireEvent.click(done);
  expect(onChange).toHaveBeenCalledWith(floor);
});

const scene = {
  people: [{ ...person, place: [1, 2] as [number, number] }],
  forklifts: [
    {
      box: [0.5, 0.2, 0.9, 0.8] as Person["box"],
      speed: 7.2,
      place: [2, 3] as [number, number],
    },
  ],
  risks: [{ person: 0, kind: "near_forklift", detail: "", forklift: 0 }],
} as const;

test("the map shows people and forklifts from above", () => {
  const { container } = show(
    <FloorMap floor={floor} scene={structuredClone(scene) as never} />,
  );
  expect(
    screen.getByLabelText("Map from above: 1 people, 1 forklifts"),
  ).toBeInTheDocument();
  expect(screen.getByText("7 km/h")).toBeInTheDocument();
  const dot = container.querySelector("circle")!;
  expect([dot.getAttribute("cx"), dot.getAttribute("cy")]).toEqual(["1", "-2"]);
  expect(container.querySelector("line.stroke-danger")).not.toBeNull();
});

test("shows a camera that the server watches", async () => {
  vi.spyOn(api, "get").mockResolvedValue({
    state: "running",
    at: "2026-12-01T10:00:00Z",
    answer: scene,
    picture: "data:image/jpeg;base64,",
  });
  show(<ServerStream camera={{ ...camera, floor, address: "rtsp://x" }} />);
  expect(await screen.findByText("Watched by the server")).toBeInTheDocument();
  expect(screen.getByText("Forklift 7 km/h")).toBeInTheDocument();
});
