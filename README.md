# TorrentHealer

This Application aims to solve the issue I faced with downloading many Linux ISO's over the years, Qbittorrent having files fail constantly and struggling to repair even when re-announcing and stopping and restarting seed attempts in .torrent files

A desktop torrent client with **Auto Health Repair**: instead of letting weak
torrents fail slowly, it detects low-seed or stalled torrents and actively
recovers them.

- React 19 + TypeScript UI (Vite, zustand)
- Python backend: FastAPI + libtorrent 2.0, WebSocket live updates
- Ships as a single Windows exe (pywebview window + PyInstaller)

## Auto Health Repair

A monitor samples every torrent every 10 s (seeds, peers, availability,
payload progress) and drives a state machine:

```
healthy → degraded → stalled → repairing → recovered | exhausted
```

When a torrent stalls, an escalating repair ladder runs (with cooldowns
between steps, each step logged in the UI's Health tab):

1. Re-announce to all existing trackers + DHT
2. Inject fresh public trackers (daily-refreshed ngosang/trackerslist)
3. Fall back to tracker-independent peer discovery (DHT/PEX/LSD)
4. Reset peer connections

If nothing works the torrent is marked *exhausted*: it retries hourly and the
Health tab shows a diagnosis (availability, what was tried, advice). Repair
can be forced per-torrent ("Repair Now") or disabled per-torrent/globally.

## Development

```powershell
# one-time setup (libtorrent needs Python <= 3.13)
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -r backend\requirements.txt
npm install

# run (two terminals)
npm run dev            # vite dev server with HMR on :5173
npm run dev:backend    # backend on :8737 + desktop window pointed at :5173

# backend without a window (API testing)
.venv\Scripts\python -m backend.app.main --headless
```

The backend REST API lives under `http://127.0.0.1:8737/api/…`; live state is
pushed over `ws://127.0.0.1:8737/ws` (1 Hz snapshots + health events).

## Release build

```powershell
npm run build:app      # builds the UI, then PyInstaller → release\TorrentHealer.exe
```

The exe is fully self-contained (UI + backend + libtorrent). App data
(settings, fastresume, tracker cache, `app.log`) lives in
`%APPDATA%\TorrentHealer`.

## Layout

```
src/                    React UI (components, zustand store, WS client)
backend/app/
  main.py               entry point (window / --dev / --headless)
  server.py, ws.py      FastAPI app + WebSocket hub
  api/                  REST routers (torrents, health, settings)
  engine/session.py     libtorrent session + alert loop
  engine/torrents.py    add/control/snapshot + fastresume persistence
  engine/health/        monitor (state machine), repair (ladder), trackers (list service)
backend/torrent_healer.spec   PyInstaller spec
```
