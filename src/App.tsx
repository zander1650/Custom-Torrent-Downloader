import { useBackendSocket } from "./api/ws";
import { DetailsPanel } from "./components/DetailsPanel";
import { StatusBar } from "./components/StatusBar";
import { Toolbar } from "./components/Toolbar";
import { TorrentList } from "./components/TorrentList";
import { useStore } from "./store";

export default function App() {
  useBackendSocket();
  const selected = useStore((s) => s.selected);
  return (
    <div className="app">
      <Toolbar />
      <main className={selected ? "split" : ""}>
        <TorrentList />
        <DetailsPanel />
      </main>
      <StatusBar />
    </div>
  );
}
