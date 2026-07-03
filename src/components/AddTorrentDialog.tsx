import { useRef, useState } from "react";
import { api } from "../api/client";

export function AddTorrentDialog({ onClose }: { onClose: () => void }) {
  const [magnet, setMagnet] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);

  const addMagnet = async () => {
    setBusy(true);
    setError("");
    try {
      await api.addMagnet(magnet.trim());
      onClose();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const addFile = async (file: File) => {
    setBusy(true);
    setError("");
    try {
      await api.addFile(file);
      onClose();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <h2>Add Torrent</h2>
        <label htmlFor="magnet-input">Magnet link</label>
        <textarea
          id="magnet-input"
          rows={3}
          placeholder="magnet:?xt=urn:btih:…"
          value={magnet}
          onChange={(e) => setMagnet(e.target.value)}
          autoFocus
        />
        <div className="modal-actions">
          <button
            className="primary"
            disabled={busy || !magnet.trim().startsWith("magnet:")}
            onClick={addMagnet}
          >
            Add Magnet
          </button>
          <button disabled={busy} onClick={() => fileInput.current?.click()}>
            Add .torrent file…
          </button>
          <button onClick={onClose}>Cancel</button>
        </div>
        <input
          ref={fileInput}
          type="file"
          accept=".torrent"
          hidden
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) addFile(f);
          }}
        />
        {error && <p className="error">{error}</p>}
      </div>
    </div>
  );
}
