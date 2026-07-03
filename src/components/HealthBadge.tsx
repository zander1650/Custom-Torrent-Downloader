import type { HealthInfo } from "../types";

const LABELS: Record<string, string> = {
  healthy: "Healthy",
  degraded: "Degraded",
  stalled: "Stalled",
  repairing: "Repairing",
  exhausted: "Needs attention",
  complete: "Complete",
  idle: "Paused",
};

export function HealthBadge({ health }: { health: HealthInfo | null }) {
  if (!health) return <span className="health-badge idle">—</span>;
  return (
    <span className={`health-badge ${health.state}`} title={health.message}>
      {health.state === "repairing" && <span className="spinner" />}
      {LABELS[health.state] ?? health.state}
    </span>
  );
}
