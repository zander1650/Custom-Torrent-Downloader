import { useState } from "react";
import { api } from "../api/client";
import { useStore } from "../store";
import { AddTorrentDialog } from "./AddTorrentDialog";
import { SettingsDialog } from "./SettingsDialog";

export function Toolbar() {
  const selected = useStore((s) => s.selected);
  const torrent = useStore((s) =>
    s.torrents.find((t) => t.infohash === s.selected),
  );
  const [showAdd, setShowAdd] = useState(false);
  const [showSettings, setShowSettings] = useState(false);

  const remove = async () => {
    if (!selected || !torrent) return;
    const deleteFiles = window.confirm(
      `Remove "${torrent.name}"?\n\nOK = also delete downloaded files\nCancel = keep files`,
    );
    // confirm() can't express "cancel the whole action", so a second confirm guards file deletion
    if (deleteFiles && !window.confirm("Really delete the downloaded files from disk?")) {
      return;
    }
    await api.remove(selected, deleteFiles);
  };

  return (
    <div className="toolbar">
      <button className="primary" onClick={() => setShowAdd(true)}>
        ＋ Add Torrent
      </button>
      <span className="toolbar-sep" />
      <button disabled={!torrent || torrent.paused} onClick={() => selected && api.pause(selected)}>
        ⏸ Pause
      </button>
      <button disabled={!torrent || !torrent.paused} onClick={() => selected && api.resume(selected)}>
        ▶ Resume
      </button>
      <button disabled={!torrent} onClick={() => selected && api.recheck(selected)}>
        ⟳ Recheck
      </button>
      <button disabled={!torrent} onClick={remove}>
        🗑 Remove
      </button>
      <span className="toolbar-sep" />
      <button
        disabled={!torrent}
        title="Run the repair ladder now"
        onClick={() => selected && api.forceRepair(selected)}
      >
        🩺 Repair Now
      </button>
      <span className="toolbar-spacer" />
      <button onClick={() => setShowSettings(true)}>⚙ Settings</button>
      {showAdd && <AddTorrentDialog onClose={() => setShowAdd(false)} />}
      {showSettings && <SettingsDialog onClose={() => setShowSettings(false)} />}
    </div>
  );
}
