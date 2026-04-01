import axios from "axios";
import type {
  ApiResponse,
  SystemStatus,
  SystemStats,
  RelayStatus,
  ModelsResponse,
  SendMessageRequest,
  SendMessageResponse,
  SendDMRequest,
  SendDMResponse,
  SetupStatus,
  StartupItem,
  CronJob,
  MemorySearchResult,
} from "../types/api";

const api = axios.create({
  baseURL: "/api",
  timeout: 30000,
});

export const status = {
  get: () => api.get<SystemStatus>("/status"),
  getStats: () => api.get<SystemStats>("/system-stats"),
};

export const relays = {
  list: () => api.get<RelayStatus[]>("/relays"),
  add: (url: string) => api.post<ApiResponse<void>>("/relays", { url }),
  remove: (url: string) => api.delete(`/relays/${encodeURIComponent(url)}`),
};

export const message = {
  send: (data: SendMessageRequest) =>
    api.post<SendMessageResponse>("/message", data),
};

export const dm = {
  send: (data: SendDMRequest) =>
    api.post<SendDMResponse>("/dm", data),
};

export const memory = {
  search: (q: string) =>
    api.get<MemorySearchResult[]>("/memory/search", { params: { q } }),
};

export const models = {
  list: () => api.get<ModelsResponse>("/models"),
  switch: (model: string) =>
    api.post<ApiResponse<void>>("/models/switch", { model }),
};

export const setup = {
  getStatus: () => api.get<SetupStatus>("/setup/status"),
  getQR: () => api.get<{ data: string }>("/setup/qr"),
  connectBunker: (url: string) =>
    api.post<ApiResponse<void>>("/setup/bunker/connect", { url }),
  startBunker: () => api.post<ApiResponse<void>>("/setup/bunker/start"),
  stopBunker: () => api.post<ApiResponse<void>>("/setup/bunker/stop"),
};

export const tier = {
  get: () => api.get<{ tier: string }>("/tier"),
  set: (tier: string) => api.post<ApiResponse<void>>("/tier", { tier }),
};

export const startup = {
  get: () => api.get<StartupItem[]>("/startup"),
};

export const cronjobs = {
  list: () => api.get<CronJob[]>("/cronjobs"),
  toggle: (name: string, enabled: boolean) =>
    api.post<ApiResponse<void>>(`/cronjobs/${name}/toggle`, { enabled }),
};

export const logs = {
  list: () => api.get<{ logs: LogEntry[] }>("/logs"),
};

export interface LogEntry {
  timestamp: string;
  level: string;
  message: string;
}

export default api;
