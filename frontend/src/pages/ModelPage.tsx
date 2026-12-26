import { useQuery } from "@tanstack/react-query";
import { Card, PageHeader, QueryState } from "../components/ui";
import { api } from "../lib/api";
import { formatNumber } from "../lib/format";
import { percent } from "../lib/safety";

type GearTest = {
  people: number;
  without: number;
  auc: number;
  found: number;
  false_alarms: number;
};
type DistanceTest = {
  mean_error: number;
  found: number;
  false_alarms: number;
};
type ModelCard = {
  forklifts: {
    weights: number;
    training: number;
    test: {
      pictures: number;
      forklifts: number;
      average_precision: number;
      found: number;
      right_alarms: number;
    };
  };
  gear: {
    weights: number;
    training: { sites: number; cameras: number };
    helmet: { sites: GearTest; cameras: GearTest };
    vest: { sites: GearTest };
  };
  distance: {
    cameras: number;
    situations: number;
    limit: number;
    person_as_ruler: DistanceTest;
    measured_floor: DistanceTest;
  };
};

function Result({ value, text }: { value: string; text: string }) {
  return (
    <div className="flex items-baseline gap-4 border-t border-line py-3">
      <b className="w-20 shrink-0 text-3xl tabular-nums">{value}</b>
      <span>{text}</span>
    </div>
  );
}

function Gear({
  name,
  place,
  test,
}: {
  name: string;
  place: string;
  test: GearTest;
}) {
  return (
    <Card title={`Missing ${name}, ${place}`}>
      <Result
        value={percent(test.found)}
        text={`of the people without a ${name} were found (${test.without} of ${test.people} test people)`}
      />
      <Result
        value={percent(test.false_alarms)}
        text={`of the people with a ${name} got a false alarm`}
      />
      <Result
        value={test.auc.toFixed(3)}
        text="ROC AUC, 1 is perfect and 0.5 is guessing"
      />
    </Card>
  );
}

function DistanceTable({
  person_as_ruler,
  measured_floor,
}: ModelCard["distance"]) {
  const rows = [
    ["Measured floor", measured_floor],
    ["Without: a person is the ruler", person_as_ruler],
  ] as const;
  return (
    <div className="mt-4 overflow-x-auto">
      <table className="w-full max-w-2xl text-left">
        <thead className="text-sm text-muted">
          <tr className="*:py-2 *:pr-4 *:font-normal">
            <th>Method</th>
            <th>Average mistake</th>
            <th>Dangers found</th>
            <th>False alarms</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(([name, test]) => (
            <tr key={name} className="border-t border-line *:py-2 *:pr-4">
              <th className="font-semibold">{name}</th>
              <td>{test.mean_error.toFixed(1)} m</td>
              <td>{percent(test.found)}</td>
              <td>{percent(test.false_alarms)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function ModelPage() {
  const card = useQuery({
    queryKey: ["model-card"],
    queryFn: () => api.get<ModelCard>("/model-card"),
    staleTime: Infinity,
  });
  return (
    <>
      <PageHeader
        title="How good is it?"
        subtitle="Measured on pictures that the networks never saw in training. Pictures of the same video are never in both parts."
      />
      <QueryState query={card}>
        {({ forklifts, gear, distance }) => (
          <div className="space-y-5">
            <div className="grid items-start gap-5 md:grid-cols-2">
              <Gear
                name="helmet"
                place="surveillance cameras"
                test={gear.helmet.cameras}
              />
              <Gear
                name="helmet"
                place="photos of building sites"
                test={gear.helmet.sites}
              />
              <Gear
                name="vest"
                place="photos of building sites"
                test={gear.vest.sites}
              />
              <Card title="Forklifts">
                <Result
                  value={percent(forklifts.test.found)}
                  text={`of ${forklifts.test.forklifts} forklifts in ${forklifts.test.pictures} test pictures were found`}
                />
                <Result
                  value={percent(forklifts.test.right_alarms)}
                  text="of the boxes are really a forklift"
                />
                <Result
                  value={forklifts.test.average_precision.toFixed(3)}
                  text="average precision at 50% overlap"
                />
              </Card>
            </div>
            <Card title="How exact are the metres?">
              <p className="max-w-prose">
                Pictures do not tell the real distance. So we simulated{" "}
                {distance.cameras} cameras and{" "}
                {formatNumber(distance.situations)} situations, with small
                mistakes like in real boxes and clicks. A person is in danger
                when a forklift is less than {distance.limit} m away.
              </p>
              <DistanceTable {...distance} />
            </Card>
            <Card title="Three networks work together">
              <ol className="max-w-prose list-decimal space-y-3 pl-5">
                <li>
                  <b>People:</b> YOLOX-tiny, a ready network that was trained by
                  Megvii on the COCO photos. We did not train it.
                </li>
                <li>
                  <b>Helmet and vest:</b> our own network looks at each person
                  alone. MobileNetV2 with a new head,{" "}
                  {formatNumber(gear.weights)} weights, trained with{" "}
                  {formatNumber(gear.training.sites)} people from construction
                  sites and {formatNumber(gear.training.cameras)} people from
                  surveillance cameras.
                </li>
                <li>
                  <b>Forklifts:</b> our own detector. It marks the middle of
                  each forklift on a map and tells its size,{" "}
                  {formatNumber(forklifts.weights)} weights, trained with{" "}
                  {formatNumber(forklifts.training)} pictures.
                </li>
              </ol>
            </Card>
            <Card title="What it cannot do">
              <ul className="max-w-prose list-disc space-y-2 pl-5">
                <li>
                  Without a measured floor the distance is only an estimate, and
                  a person of 1.7 m is the ruler. The floor has to be flat.
                </li>
                <li>
                  People smaller than 40 pixels are counted, but helmet and vest
                  are not checked.
                </li>
                <li>
                  It helps a safety officer. It does not replace barriers,
                  training or a stop button.
                </li>
              </ul>
            </Card>
          </div>
        )}
      </QueryState>
    </>
  );
}
