import { useCallback, useEffect, useState } from "react";
import { api } from "../api/client";
import { useStore } from "../store";
import type { HealthReport, Torrent } from "../types";
import { formatTime } from "../utils";

const EVENT_ICONS: Record<string, string> = {
  state_change: "•",
  repair_action: "🔧",
  recovered: "✅",
  exhausted: "⚠️",
};

export function HealthTab({ torrent }: { torrent: Torrent }) {
  const ih = torrent.infohash;
  const [report, setReport] = useState<HealthReport | null>(null);
  // WS events bump this so the log refreshes immediately, not just on the poll
  const liveEventCount = useStore((s) => s.healthEvents[ih]?.length ?? 0);

  const refresh = useCallback(() => {
    api.healthReport(ih).then(setReport).catch(() => setReport(null));
  }, [ih]);

  useEffect(() => {
    refresh();
    const t = setInterval(refresh, 5000);
    return () => clearInterval(t);
  }, [refresh, liveEventCount]);

  if (!report) return <div className="tab-body dim">Loading health report…</div>;
  const { diagnosis, log } = report;
  const health = torrent.health;

  return (
    <div className="tab-body health-tab">
      <div className="health-summary">
        <div className="health-score">
          <div className={`score-ring ${health?.state ?? "idle"}`}>
            {diagnosis.score}
          </div>
          <span>Health score</span>
        </div>
        <dl className="health-facts">
          <dt>Availability</dt>
          <dd>
            {diagnosis.availability.toFixed(2)}
            {diagnosis.availability < 1 && torrent.has_metadata && (
              <span className="warn"> — no complete copy visible</span>
            )}
          </dd>
          <dt>Swarm</dt>
          <dd>
            {diagnosis.swarm_seeds} seeds / {diagnosis.swarm_peers} peers
          </dd>
          <dt>Repair attempts</dt>
          <dd>{diagnosis.repair_attempts}</dd>
          <dt>Auto-repair</dt>
          <dd>
            <label className="toggle">
              <input
                type="checkbox"
                checked={health?.auto_repair ?? true}
                onChange={(e) =>
                  api.setOptions(ih, { auto_repair: e.target.checked })
                }
              />
              {health?.auto_repair ?? true ? "On" : "Off"}
            </label>
          </dd>
        </dl>
        <button className="primary" onClick={() => api.forceRepair(ih)}>
          🩺 Repair Now
        </button>
      </div>

      {diagnosis.advice.length > 0 && (
        <div className="diagnosis-card">
          <h4>Diagnosis</h4>
          {diagnosis.advice.map((a) => (
            <p key={a}>{a}</p>
          ))}
        </div>
      )}

      <h4>Repair log</h4>
      {log.length === 0 ? (
        <p className="dim">Nothing to report — this torrent hasn’t needed attention.</p>
      ) : (
        <ul className="health-log">
          {[...log].reverse().map((e, i) => (
            <li key={`${e.time}-${i}`} className={e.event}>
              <span className="log-time">{formatTime(e.time)}</span>
              <span className="log-icon">{EVENT_ICONS[e.event] ?? "•"}</span>
              <span>{e.detail}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
