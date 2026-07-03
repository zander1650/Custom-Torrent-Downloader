export interface HealthInfo {
  state: "healthy" | "degraded" | "stalled" | "repairing" | "exhausted" | "complete" | "idle";
  score: number;
  message: string;
  auto_repair: boolean;
}

export interface Torrent {
  infohash: string;
  name: string;
  state: string;
  paused: boolean;
  has_metadata: boolean;
  progress: number;
  size: number;
  downloaded: number;
  download_rate: number;
  upload_rate: number;
  eta: number | null;
  num_seeds: number;
  num_peers: number;
  swarm_seeds: number;
  swarm_peers: number;
  availability: number;
  ratio: number;
  save_path: string;
  sequential: boolean;
  added_time: number;
  health: HealthInfo | null;
}

export interface SessionStats {
  download_rate: number;
  upload_rate: number;
  dht_nodes: number;
}

export interface TorrentFile {
  index: number;
  path: string;
  size: number;
  progress: number;
  priority: number;
}

export interface Tracker {
  url: string;
  tier: number;
  message: string;
  fails: number;
  verified: boolean;
}

export interface Peer {
  ip: string;
  client: string;
  progress: number;
  download_rate: number;
  upload_rate: number;
  sources: string[];
}

export interface TorrentDetails {
  infohash: string;
  name: string;
  comment: string;
  files: TorrentFile[];
  trackers: Tracker[];
  peers: Peer[];
  pieces: number;
  piece_size: number;
}

export interface HealthLogEntry {
  time: number;
  event: string;
  detail: string;
  state?: string;
  action?: string;
}

export interface Diagnosis {
  state: string;
  score: number;
  availability: number;
  swarm_seeds: number;
  swarm_peers: number;
  repair_attempts: number;
  advice: string[];
}

export interface HealthReport {
  diagnosis: Diagnosis;
  log: HealthLogEntry[];
}

export interface HealthSettings {
  enabled: boolean;
  check_interval_seconds: number;
  stall_minutes: number;
  min_seeds: number;
  step_cooldown_seconds: number;
  exhausted_retry_minutes: number;
}

export interface Settings {
  download_dir: string;
  listen_port: number;
  enable_upnp: boolean;
  enable_dht: boolean;
  enable_pex: boolean;
  enable_lsd: boolean;
  download_limit_kib: number;
  upload_limit_kib: number;
  max_connections: number;
  health: HealthSettings;
}
