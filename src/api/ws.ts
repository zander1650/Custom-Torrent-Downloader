import { useEffect } from "react";
import { useStore } from "../store";
import { WS_URL } from "./client";

/** Connects to the backend WebSocket and feeds snapshots/events into the store. */
export function useBackendSocket() {
  const setConnected = useStore((s) => s.setConnected);
  const applySnapshot = useStore((s) => s.applySnapshot);
  const addHealthEvent = useStore((s) => s.addHealthEvent);

  useEffect(() => {
    let ws: WebSocket | null = null;
    let closed = false;
    let retry: ReturnType<typeof setTimeout>;

    const connect = () => {
      ws = new WebSocket(WS_URL);
      ws.onopen = () => setConnected(true);
      ws.onmessage = (msg) => {
        const data = JSON.parse(msg.data);
        if (data.type === "snapshot") {
          applySnapshot(data.torrents, data.session);
        } else if (data.type === "health_event") {
          addHealthEvent(data.infohash, data);
        }
      };
      ws.onclose = () => {
        setConnected(false);
        if (!closed) retry = setTimeout(connect, 2000);
      };
      ws.onerror = () => ws?.close();
    };
    connect();

    return () => {
      closed = true;
      clearTimeout(retry);
      ws?.close();
    };
  }, [setConnected, applySnapshot, addHealthEvent]);
}
