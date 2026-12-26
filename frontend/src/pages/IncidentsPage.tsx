import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { IncidentRow } from "../components/IncidentRow";
import { useToast } from "../components/toast";
import {
  Button,
  Card,
  EmptyState,
  PageHeader,
  QueryState,
  Select,
} from "../components/ui";
import { api, downloadFile, query, type Page } from "../lib/api";
import { useAuth } from "../lib/auth";
import { useFilters } from "../lib/hooks";
import { kinds, type Camera, type Incident } from "../lib/safety";

export function IncidentsPage() {
  const { user } = useAuth();
  const toast = useToast();
  const { get, setFilter } = useFilters();
  const page = Number(get("page")) || 1;
  const filters = {
    status: get("status") || "open",
    kind: get("kind"),
    camera_id: get("camera_id"),
  };
  const shown = {
    ...filters,
    status: filters.status === "all" ? "" : filters.status,
  };
  const incidents = useQuery({
    queryKey: ["incidents", shown, page],
    queryFn: () =>
      api.get<Page<Incident>>(`/incidents${query({ ...shown, page })}`),
    placeholderData: keepPreviousData,
  });
  const cameras = useQuery({
    queryKey: ["cameras"],
    queryFn: () => api.get<Camera[]>("/cameras"),
  });

  return (
    <>
      <PageHeader title="Incidents">
        <Select
          hideLabel
          label="Status"
          value={filters.status}
          onChange={(event) => setFilter("status", event.target.value)}
          options={[
            { value: "open", label: "Open" },
            { value: "closed", label: "Closed" },
            { value: "all", label: "Open and closed" },
          ]}
        />
        <Select
          hideLabel
          label="Risk"
          value={filters.kind}
          onChange={(event) => setFilter("kind", event.target.value)}
          options={[
            { value: "", label: "All risks" },
            ...Object.entries(kinds).map(([value, { label }]) => ({
              value,
              label,
            })),
          ]}
        />
        <Select
          hideLabel
          label="Camera"
          value={filters.camera_id}
          onChange={(event) => setFilter("camera_id", event.target.value)}
          options={[
            { value: "", label: "All cameras" },
            ...(cameras.data ?? []).map((c) => ({
              value: c.id,
              label: c.name,
            })),
          ]}
        />
        {user?.role !== "supervisor" && (
          <Button
            variant="secondary"
            onClick={() =>
              void downloadFile(
                `/incidents/report.csv${query(shown)}`,
                "safemotion-incidents.csv",
              ).catch(toast.error)
            }
          >
            <Download className="size-4" aria-hidden /> CSV
          </Button>
        )}
      </PageHeader>
      <Card>
        <QueryState query={incidents}>
          {({ items, total, page_size }) =>
            total === 0 ? (
              <EmptyState title="No incidents">
                Nothing matches this filter.
              </EmptyState>
            ) : (
              <>
                <ul className="-my-2 grid gap-x-8 lg:grid-cols-2">
                  {items.map((incident) => (
                    <li key={incident.id} className="border-b border-line">
                      <IncidentRow incident={incident} />
                    </li>
                  ))}
                </ul>
                <div className="mt-6 flex items-center justify-between gap-3">
                  <span className="text-muted">{total} incidents</span>
                  {total > page_size && (
                    <span className="flex gap-2">
                      <Button
                        variant="secondary"
                        disabled={page === 1}
                        onClick={() => setFilter("page", String(page - 1))}
                      >
                        Newer
                      </Button>
                      <Button
                        variant="secondary"
                        disabled={page * page_size >= total}
                        onClick={() => setFilter("page", String(page + 1))}
                      >
                        Older
                      </Button>
                    </span>
                  )}
                </div>
              </>
            )
          }
        </QueryState>
      </Card>
    </>
  );
}
