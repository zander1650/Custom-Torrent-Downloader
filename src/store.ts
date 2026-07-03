import { create } from "zustand";
import type { HealthLogEntry, SessionStats, Torrent } from "./types";

interface AppStore {
  connected: boolean;
  torrents: Torrent[];
  session: SessionStats;
  selected: string | null;
  // live health events per torrent, appended from the WebSocket
  healthEvents: Record<string, HealthLogEntry[]>;
  setConnected: (connected: boolean) => void;
  applySnapshot: (torrents: Torrent[], session: SessionStats) => void;
  addHealthEvent: (infohash: string, entry: HealthLogEntry) => void;
  select: (infohash: string | null) => void;
}

export const useStore = create<AppStore>((set) => ({
  connected: false,
  torrents: [],
  session: { download_rate: 0, upload_rate: 0, dht_nodes: 0 },
  selected: null,
  healthEvents: {},
  setConnected: (connected) => set({ connected }),
  applySnapshot: (torrents, session) =>
    set((s) => ({
      torrents,
      session,
      selected:
        s.selected && torrents.some((t) => t.infohash === s.selected)
          ? s.selected
          : null,
    })),
  addHealthEvent: (infohash, entry) =>
    set((s) => ({
      healthEvents: {
        ...s.healthEvents,
        [infohash]: [...(s.healthEvents[infohash] ?? []), entry].slice(-100),
      },
    })),
  select: (selected) => set({ selected }),
}));
