import { useStore } from "../store";
import type { Torrent } from "../types";
import { formatBytes, formatEta, formatSpeed } from "../utils";
import { HealthBadge } from "./HealthBadge";

const STATE_LABELS: Record<string, string> = {
  downloading: "Downloading",
  downloading_metadata: "Fetching metadata",
  seeding: "Seeding",
  finished: "Finished",
  paused: "Paused",
  checking_files: "Checking",
  checking_resume_data: "Checking",
};

function Row({ torrent }: { torrent: Torrent }) {
  const selected = useStore((s) => s.selected === torrent.infohash);
  const select = useStore((s) => s.select);
  const pct = torrent.progress * 100;
  return (
    <tr
      className={selected ? "selected" : ""}
      onClick={() => select(selected ? null : torrent.infohash)}
    >
      <td className="col-name" title={torrent.name}>
        {torrent.name}
      </td>
      <td className="col-size">{torrent.has_metadata ? formatBytes(torrent.size) : "—"}</td>
      <td className="col-progress">
        <div className="progress-track">
          <div
            className={`progress-fill ${torrent.paused ? "paused" : ""}`}
            style={{ width: `${pct}%` }}
          />
          <span className="progress-label">{pct.toFixed(1)}%</span>
        </div>
      </td>
      <td>{STATE_LABELS[torrent.state] ?? torrent.state}</td>
      <td>
        <HealthBadge health={torrent.health} />
      </td>
      <td className="col-num">{formatSpeed(torrent.download_rate)}</td>
      <td className="col-num">{formatSpeed(torrent.upload_rate)}</td>
      <td className="col-num">
        {torrent.num_seeds} <span className="dim">({torrent.swarm_seeds})</span>
      </td>
      <td className="col-num">
        {torrent.num_peers} <span className="dim">({torrent.swarm_peers})</span>
      </td>
      <td className="col-num">{formatEta(torrent.eta)}</td>
    </tr>
  );
}

export function TorrentList() {
  const torrents = useStore((s) => s.torrents);
  if (torrents.length === 0) {
    return (
      <div className="empty-state">
        <h2>No torrents yet</h2>
        <p>Click “＋ Add Torrent” and paste a magnet link or pick a .torrent file.</p>
      </div>
    );
  }
  return (
    <div className="torrent-list">
      <table>
        <thead>
          <tr>
            <th className="col-name">Name</th>
            <th>Size</th>
            <th className="col-progress">Progress</th>
            <th>Status</th>
            <th>Health</th>
            <th className="col-num">Down</th>
            <th className="col-num">Up</th>
            <th className="col-num">Seeds</th>
            <th className="col-num">Peers</th>
            <th className="col-num">ETA</th>
          </tr>
        </thead>
        <tbody>
          {torrents.map((t) => (
            <Row key={t.infohash} torrent={t} />
          ))}
        </tbody>
      </table>
    </div>
  );
}
