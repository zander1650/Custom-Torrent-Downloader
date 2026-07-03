import type { HealthReport, Settings, TorrentDetails } from "../types";

// dev: vite serves the UI, backend is on 8737; prod: same origin
export const API_BASE = import.meta.env.DEV ? "http://127.0.0.1:8737" : "";
export const WS_URL = import.meta.env.DEV
  ? "ws://127.0.0.1:8737/ws"
  : `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws`;

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(`${API_BASE}${path}`, init);
  if (!resp.ok) {
    let detail = resp.statusText;
    try {
      detail = (await resp.json()).detail ?? detail;
    } catch {
      /* not json */
    }
    throw new Error(detail);
  }
  return resp.json();
}

function post(path: string, body?: unknown) {
  return request(path, {
    method: "POST",
    ...(body !== undefined && {
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  });
}

export const api = {
  addMagnet: (magnet: string, savePath?: string) =>
    post("/api/torrents", { magnet, save_path: savePath || null }),
  addFile: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request("/api/torrents/file", { method: "POST", body: form });
  },
  details: (ih: string) => request<TorrentDetails>(`/api/torrents/${ih}`),
  pause: (ih: string) => post(`/api/torrents/${ih}/pause`),
  resume: (ih: string) => post(`/api/torrents/${ih}/resume`),
  recheck: (ih: string) => post(`/api/torrents/${ih}/recheck`),
  reannounce: (ih: string) => post(`/api/torrents/${ih}/reannounce`),
  remove: (ih: string, deleteFiles: boolean) =>
    request(`/api/torrents/${ih}?delete_files=${deleteFiles}`, { method: "DELETE" }),
  setFilePriorities: (ih: string, priorities: number[]) =>
    post(`/api/torrents/${ih}/files`, { priorities }),
  setOptions: (
    ih: string,
    options: {
      sequential?: boolean;
      download_limit_kib?: number;
      upload_limit_kib?: number;
      auto_repair?: boolean;
    },
  ) => post(`/api/torrents/${ih}/options`, options),
  forceRepair: (ih: string) => post(`/api/torrents/${ih}/repair`),
  healthReport: (ih: string) => request<HealthReport>(`/api/health/${ih}`),
  getSettings: () => request<Settings>("/api/settings"),
  putSettings: (settings: Settings) =>
    request<Settings>("/api/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(settings),
    }),
};
