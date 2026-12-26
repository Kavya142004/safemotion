/** 24 columns, one for each hour of the day. */
export function HourChart({ hours }: { hours: Record<string, number> }) {
  const counts = Array.from({ length: 24 }, (_, hour) => hours[hour] ?? 0);
  const max = Math.max(...counts);
  if (max === 0) return <p className="text-muted">No incidents yet.</p>;
  const worst = counts.indexOf(max);
  return (
    <div>
      <ul className="flex h-32 items-end gap-0.5">
        {counts.map((count, hour) => {
          const text = `${hour}:00, ${count} incidents`;
          return (
            <li
              key={hour}
              title={text}
              className="flex h-full flex-1 flex-col justify-end text-center"
            >
              <span className="sr-only">{text}</span>
              {hour === worst && (
                <span aria-hidden className="text-sm tabular-nums">
                  {count}
                </span>
              )}
              <div
                className="rounded-t"
                style={{
                  height: count ? `${4 + (count / max) * 76}%` : "2px",
                  background: count ? "var(--series-1)" : "var(--line)",
                }}
              />
            </li>
          );
        })}
      </ul>
      <div
        className="mt-1 grid grid-cols-4 border-t border-line pt-1 text-sm text-muted"
        aria-hidden
      >
        {["0:00", "6:00", "12:00", "18:00"].map((time) => (
          <span key={time}>{time}</span>
        ))}
      </div>
    </div>
  );
}
