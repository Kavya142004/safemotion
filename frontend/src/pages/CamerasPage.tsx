import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Photo } from "../components/Photo";
import { Zones } from "../components/SceneMarks";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  FormError,
  Input,
  Modal,
  PageHeader,
  QueryState,
} from "../components/ui";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { describeRules, type Camera } from "../lib/safety";

function NewCamera({ onClose }: { onClose: () => void }) {
  const queries = useQueryClient();
  const navigate = useNavigate();
  const [name, setName] = useState("");
  const create = useMutation({
    mutationFn: () => api.post<Camera>("/cameras", { name }),
    onSuccess: (camera) => {
      void queries.invalidateQueries({ queryKey: ["cameras"] });
      navigate(`/app/cameras/${camera.id}`);
    },
  });
  return (
    <Modal title="New camera" onClose={onClose}>
      <form
        className="space-y-4"
        onSubmit={(event) => {
          event.preventDefault();
          create.mutate();
        }}
      >
        <Input
          label="Name of the place"
          placeholder="Loading dock 2"
          required
          minLength={2}
          maxLength={80}
          autoFocus
          value={name}
          onChange={(event) => setName(event.target.value)}
        />
        <FormError>{create.error?.message}</FormError>
        <Button type="submit" loading={create.isPending}>
          Add camera
        </Button>
      </form>
    </Modal>
  );
}

export function CamerasPage() {
  const { user } = useAuth();
  const [open, setOpen] = useState(false);
  const cameras = useQuery({
    queryKey: ["cameras"],
    queryFn: () => api.get<Camera[]>("/cameras"),
  });
  return (
    <>
      <PageHeader
        title="Cameras and rules"
        subtitle="Every place has its own rules, because an office door is not a loading dock."
      >
        {user?.role !== "supervisor" && (
          <Button onClick={() => setOpen(true)}>New camera</Button>
        )}
      </PageHeader>
      <QueryState query={cameras}>
        {(list) =>
          list.length === 0 ? (
            <Card>
              <EmptyState title="No camera yet" />
            </Card>
          ) : (
            <ul className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
              {list.map((camera) => (
                <li key={camera.id}>
                  <Link
                    to={`/app/cameras/${camera.id}`}
                    className="block overflow-hidden rounded-card border border-line bg-surface hover:border-line-strong"
                  >
                    <div className="relative">
                      <Photo
                        path={`/cameras/${camera.id}/picture`}
                        alt=""
                        className="aspect-video object-cover"
                      />
                      <Zones zones={camera.zones} />
                    </div>
                    <div className="px-5 py-4">
                      <h2 className="text-lg font-bold">{camera.name}</h2>
                      <p className="text-muted">
                        Checks {describeRules(camera)}
                      </p>
                      <p className="mt-2 flex flex-wrap gap-2 empty:hidden">
                        {camera.address && (
                          <Badge tone="success">Watched by the server</Badge>
                        )}
                        {camera.floor && (
                          <Badge tone="neutral">Floor is measured</Badge>
                        )}
                      </p>
                    </div>
                  </Link>
                </li>
              ))}
            </ul>
          )
        }
      </QueryState>
      {open && <NewCamera onClose={() => setOpen(false)} />}
    </>
  );
}
