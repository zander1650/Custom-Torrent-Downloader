import { useEffect, useState } from "react";
import { api } from "../api/client";
import { useStore } from "../store";
import type { TorrentDetails } from "../types";
import { formatBytes, formatSpeed } from "../utils";
import { HealthTab } from "./HealthTab";

const TABS = ["General", "Files", "Trackers", "Peers", "Health"] as const;
type Tab = (typeof TABS)[number];

export function DetailsPanel() {
  const torrent = useStore((s) =>
    s.torrents.find((t) => t.infohash === s.selected),
  );
  const [tab, setTab] = useState<Tab>("General");
  const [fetched, setFetched] = useState<TorrentDetails | null>(null);

  const ih = torrent?.infohash;
  useEffect(() => {
    if (!ih) return;
    const load = () => api.details(ih).then(setFetched).catch(() => {});
    load();
    const t = setInterval(load, 3000);
    return () => clearInterval(t);
  }, [ih]);

  if (!torrent) return null;
  // ignore data from a previously selected torrent while the new fetch is in flight
  const details = fetched && fetched.infohash === ih ? fetched : null;

  return (
    <div className="details-panel">
      <div className="tabs">
        {TABS.map((t) => (
          <button
            key={t}
            className={tab === t ? "tab active" : "tab"}
            onClick={() => setTab(t)}
          >
            {t}
            {t === "Health" && torrent.health && ["stalled", "repairing", "exhausted"].includes(torrent.health.state) && (
              <span className="tab-alert">●</span>
            )}
          </button>
        ))}
      </div>

      {tab === "General" && (
        <div className="tab-body">
          <dl className="detail-grid">
            <dt>Name</dt>
            <dd>{torrent.name}</dd>
            <dt>Save path</dt>
            <dd>{torrent.save_path}</dd>
            <dt>Size</dt>
            <dd>
              {formatBytes(torrent.downloaded)} of {formatBytes(torrent.size)} (
              {(torrent.progress * 100).toFixed(1)}%)
            </dd>
            <dt>Infohash</dt>
            <dd className="mono">{torrent.infohash}</dd>
            <dt>Ratio</dt>
            <dd>{torrent.ratio.toFixed(2)}</dd>
            <dt>Availability</dt>
            <dd>{torrent.availability.toFixed(2)}</dd>
            <dt>Pieces</dt>
            <dd>
              {details ? `${details.pieces} × ${formatBytes(details.piece_size)}` : "…"}
            </dd>
            <dt>Sequential</dt>
            <dd>
              <label className="toggle">
                <input
                  type="checkbox"
                  checked={torrent.sequential}
                  onChange={(e) =>
                    api.setOptions(torrent.infohash, { sequential: e.target.checked })
                  }
                />
                {torrent.sequential ? "On" : "Off"}
              </label>
            </dd>
          </dl>
        </div>
      )}

      {tab === "Files" && (
        <div className="tab-body">
          {!details || details.files.length === 0 ? (
            <p className="dim">No file list yet (waiting for metadata).</p>
          ) : (
            <table className="sub-table">
              <thead>
                <tr>
                  <th>Download</th>
                  <th className="col-name">File</th>
                  <th>Size</th>
                  <th>Progress</th>
                </tr>
              </thead>
              <tbody>
                {details.files.map((f) => (
                  <tr key={f.index}>
                    <td>
                      <input
                        type="checkbox"
                        checked={f.priority > 0}
                        onChange={(e) => {
                          const priorities = details.files.map((x) =>
                            x.index === f.index ? (e.target.checked ? 4 : 0) : x.priority,
                          );
                          api.setFilePriorities(torrent.infohash, priorities);
                        }}
                      />
                    </td>
                    <td className="col-name" title={f.path}>
                      {f.path}
                    </td>
                    <td>{formatBytes(f.size)}</td>
                    <td>{(f.progress * 100).toFixed(1)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      {tab === "Trackers" && (
        <div className="tab-body">
          {!details || details.trackers.length === 0 ? (
            <p className="dim">No trackers — this torrent relies on DHT/PEX.</p>
          ) : (
            <table className="sub-table">
              <thead>
                <tr>
                  <th className="col-name">URL</th>
                  <th>Tier</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {details.trackers.map((t) => (
                  <tr key={t.url}>
                    <td className="col-name mono">{t.url}</td>
                    <td>{t.tier}</td>
                    <td className={t.message ? "warn" : ""}>
                      {t.message || (t.verified ? "working" : "…")}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      {tab === "Peers" && (
        <div className="tab-body">
          {!details || details.peers.length === 0 ? (
            <p className="dim">No connected peers.</p>
          ) : (
            <table className="sub-table">
              <thead>
                <tr>
                  <th>Address</th>
                  <th className="col-name">Client</th>
                  <th>Found via</th>
                  <th>Progress</th>
                  <th className="col-num">Down</th>
                  <th className="col-num">Up</th>
                </tr>
              </thead>
              <tbody>
                {details.peers.map((p) => (
                  <tr key={p.ip}>
                    <td className="mono">{p.ip}</td>
                    <td className="col-name">{p.client}</td>
                    <td>{p.sources.join(", ")}</td>
                    <td>{(p.progress * 100).toFixed(0)}%</td>
                    <td className="col-num">{formatSpeed(p.download_rate)}</td>
                    <td className="col-num">{formatSpeed(p.upload_rate)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      {tab === "Health" && <HealthTab torrent={torrent} />}
    </div>
  );
}
