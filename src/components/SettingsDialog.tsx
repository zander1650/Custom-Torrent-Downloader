import { useEffect, useState } from "react";
import { api } from "../api/client";
import type { Settings } from "../types";

export function SettingsDialog({ onClose }: { onClose: () => void }) {
  const [settings, setSettings] = useState<Settings | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api.getSettings().then(setSettings).catch((e) => setError(String(e)));
  }, []);

  const save = async () => {
    if (!settings) return;
    try {
      await api.putSettings(settings);
      onClose();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  if (!settings) {
    return (
      <div className="modal-backdrop" onClick={onClose}>
        <div className="modal">{error || "Loading…"}</div>
      </div>
    );
  }

  const set = (patch: Partial<Settings>) => setSettings({ ...settings, ...patch });
  const setHealth = (patch: Partial<Settings["health"]>) =>
    setSettings({ ...settings, health: { ...settings.health, ...patch } });

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal wide" onClick={(e) => e.stopPropagation()}>
        <h2>Settings</h2>

        <h3>Downloads</h3>
        <div className="form-grid">
          <label htmlFor="s-dir">Download folder</label>
          <input
            id="s-dir"
            value={settings.download_dir}
            onChange={(e) => set({ download_dir: e.target.value })}
          />
          <label htmlFor="s-dl">Download limit (KiB/s, 0 = unlimited)</label>
          <input
            id="s-dl"
            type="number"
            min={0}
            value={settings.download_limit_kib}
            onChange={(e) => set({ download_limit_kib: +e.target.value })}
          />
          <label htmlFor="s-ul">Upload limit (KiB/s, 0 = unlimited)</label>
          <input
            id="s-ul"
            type="number"
            min={0}
            value={settings.upload_limit_kib}
            onChange={(e) => set({ upload_limit_kib: +e.target.value })}
          />
        </div>

        <h3>Network</h3>
        <div className="form-grid">
          <label htmlFor="s-port">Listen port</label>
          <input
            id="s-port"
            type="number"
            min={1024}
            max={65535}
            value={settings.listen_port}
            onChange={(e) => set({ listen_port: +e.target.value })}
          />
          <label htmlFor="s-conn">Max connections</label>
          <input
            id="s-conn"
            type="number"
            min={10}
            value={settings.max_connections}
            onChange={(e) => set({ max_connections: +e.target.value })}
          />
        </div>
        <div className="check-row">
          <label>
            <input
              type="checkbox"
              checked={settings.enable_dht}
              onChange={(e) => set({ enable_dht: e.target.checked })}
            />
            DHT
          </label>
          <label>
            <input
              type="checkbox"
              checked={settings.enable_lsd}
              onChange={(e) => set({ enable_lsd: e.target.checked })}
            />
            Local peer discovery
          </label>
          <label>
            <input
              type="checkbox"
              checked={settings.enable_upnp}
              onChange={(e) => set({ enable_upnp: e.target.checked })}
            />
            UPnP / NAT-PMP
          </label>
        </div>

        <h3>Auto Health Repair</h3>
        <div className="check-row">
          <label>
            <input
              type="checkbox"
              checked={settings.health.enabled}
              onChange={(e) => setHealth({ enabled: e.target.checked })}
            />
            Automatically repair stalled torrents
          </label>
        </div>
        <div className="form-grid">
          <label htmlFor="s-stall">Consider stalled after (minutes)</label>
          <input
            id="s-stall"
            type="number"
            min={1}
            step={0.5}
            value={settings.health.stall_minutes}
            onChange={(e) => setHealth({ stall_minutes: +e.target.value })}
          />
          <label htmlFor="s-seeds">Minimum healthy seed count</label>
          <input
            id="s-seeds"
            type="number"
            min={1}
            value={settings.health.min_seeds}
            onChange={(e) => setHealth({ min_seeds: +e.target.value })}
          />
          <label htmlFor="s-cool">Wait between repair steps (seconds)</label>
          <input
            id="s-cool"
            type="number"
            min={10}
            value={settings.health.step_cooldown_seconds}
            onChange={(e) => setHealth({ step_cooldown_seconds: +e.target.value })}
          />
        </div>

        {error && <p className="error">{error}</p>}
        <div className="modal-actions">
          <button className="primary" onClick={save}>
            Save
          </button>
          <button onClick={onClose}>Cancel</button>
        </div>
      </div>
    </div>
  );
}
