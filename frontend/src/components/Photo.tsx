import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { api } from "../lib/api";
import { cx } from "./ui";

type Props = { path: string; alt: string; className?: string };

/** Pictures are private, so they need the access token. An <img> alone cannot send it. */
export function Photo({ path, alt, className }: Props) {
  const photo = useQuery({
    queryKey: ["photo", path],
    queryFn: () => api.blob(path),
    staleTime: Infinity,
    retry: false,
  });
  const [url, setUrl] = useState("");
  useEffect(() => {
    if (!photo.data) return;
    const objectUrl = URL.createObjectURL(photo.data);
    setUrl(objectUrl);
    return () => URL.revokeObjectURL(objectUrl);
  }, [photo.data]);
  if (!url)
    return (
      <div
        className={cx(
          "flex aspect-video w-full items-center justify-center bg-hover",
          className,
        )}
      >
        {photo.isError && <p className="p-4 text-muted">No picture yet</p>}
      </div>
    );
  return <img src={url} alt={alt} className={cx("block w-full", className)} />;
}
