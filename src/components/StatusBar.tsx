import { useStore } from "../store";
import { formatSpeed } from "../utils";

export function StatusBar() {
  const session = useStore((s) => s.session);
  const connected = useStore((s) => s.connected);
  const torrents = useStore((s) => s.torrents);
  const repairing = torrents.filter(
    (t) => t.health && ["stalled", "repairing", "exhausted"].includes(t.health.state),
  ).length;

  return (
    <div className="status-bar">
      <span className={connected ? "conn ok" : "conn bad"}>
        {connected ? "● Connected" : "○ Reconnecting…"}
      </span>
      {repairing > 0 && (
        <span className="warn">🩺 {repairing} torrent(s) under repair</span>
      )}
      <span className="toolbar-spacer" />
      <span>DHT: {session.dht_nodes} nodes</span>
      <span>▼ {formatSpeed(session.download_rate) || "0 B/s"}</span>
      <span>▲ {formatSpeed(session.upload_rate) || "0 B/s"}</span>
    </div>
  );
}
