import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { BarList } from "../components/charts";
import { HourChart } from "../components/HourChart";
import { IncidentRow } from "../components/IncidentRow";
import {
  buttonClass,
  Card,
  EmptyState,
  PageHeader,
  QueryState,
  Stat,
} from "../components/ui";
import { api, type Page } from "../lib/api";
import { useAuth } from "../lib/auth";
import { duration, kinds, type Incident, type Kind } from "../lib/safety";

type Totals = {
  open: number;
  closed: number;
  watched_seconds: number;
  kinds: Partial<Record<Kind, number>>;
  hours: Record<string, number>;
  cameras: { id: string; name: string; open: number }[];
};

export function DashboardPage() {
  const { user } = useAuth();
  const totals = useQuery({
    queryKey: ["dashboard"],
    queryFn: () =>
      api.get<Totals>(`/dashboard?minutes=${-new Date().getTimezoneOffset()}`),
  });
  const newest = useQuery({
    queryKey: ["incidents", "newest"],
    queryFn: () =>
      api.get<Page<Incident>>("/incidents?status=open&page_size=5"),
  });
  return (
    <>
      <PageHeader title={`Hello, ${user?.full_name.split(" ")[0]}`}>
        <Link to="/app/watch" className={buttonClass()}>
          Start watching
        </Link>
      </PageHeader>
      <QueryState query={totals}>
        {(t) => (
          <>
            <div className="mb-5 grid gap-4 sm:grid-cols-3">
              <Stat label="Open incidents" value={t.open} />
              <Stat
                label="Closed"
                value={t.closed}
                note="in the last 30 days"
              />
              <Stat label="Time watched" value={duration(t.watched_seconds)} />
            </div>
            <div className="grid items-start gap-5 lg:grid-cols-[1.25fr_1fr] *:min-w-0">
              <Card
                title="Newest open incidents"
                action={
                  <Link to="/app/incidents" className="font-semibold underline">
                    All incidents
                  </Link>
                }
              >
                <QueryState query={newest}>
                  {({ items }) =>
                    items.length ? (
                      <ul className="-my-3 divide-y divide-line">
                        {items.map((incident) => (
                          <li key={incident.id}>
                            <IncidentRow incident={incident} />
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <EmptyState title="No open incidents" />
                    )
                  }
                </QueryState>
              </Card>
              <div className="space-y-5">
                <Card title="Which risks, last 30 days">
                  <BarList
                    data={Object.entries(kinds)
                      .map(([kind, { label }]) => ({
                        label,
                        value: t.kinds[kind as Kind] ?? 0,
                      }))
                      .sort((a, b) => b.value - a.value)}
                  />
                </Card>
                <Card title="At which time of the day">
                  <HourChart hours={t.hours} />
                </Card>
                <Card title="Open incidents per camera">
                  <ul className="-my-2 divide-y divide-line">
                    {t.cameras.map((camera) => (
                      <li key={camera.id}>
                        <Link
                          to={`/app/cameras/${camera.id}`}
                          className="flex justify-between py-2.5 hover:underline"
                        >
                          {camera.name}
                          <b className="tabular-nums">{camera.open}</b>
                        </Link>
                      </li>
                    ))}
                  </ul>
                </Card>
              </div>
            </div>
          </>
        )}
      </QueryState>
    </>
  );
}
