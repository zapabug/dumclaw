export interface ApiResponse<T> {
  success: boolean;
  data?: T;
  error?: string;
}

export interface SystemStatus {
  name: string;
  tier: "dum" | "agent" | "pro";
  tier_color: string;
  model: string;
  npub: string;
  npub_view: string;
  npub_label: string;
  dumclaw_npub: string | null;
  owner_npub: string | null;
  owner_npub_short: string | null;
  has_owner: boolean;
  signing_mode: string;
  uptime: string;
  memory_entries: number;
  memory_encrypted: string;
  skills_active: number;
}

export interface SystemStats {
  ram: number;
  cpu: number;
  gpu: number;
  vram_used: number;
  vram_total: number;
  has_gpu: boolean;
  time: string;
  llm_ready: boolean;
  llm_model: string;
}

export interface RelayStatus {
  url: string;
  connected: boolean;
  error: string | null;
}

export interface MemorySearchResult {
  id: string;
  content: string;
  timestamp: string;
  tags: string[];
}

export interface ModelInfo {
  name: string;
  size: number;
  modified: string;
}

export interface ModelsResponse {
  models: string[];
  current: string;
  tier?: string;
  has_cloud_models?: boolean;
  has_custom_models?: boolean;
}

export interface SendMessageRequest {
  message: string;
}

export interface SendMessageResponse {
  response: string;
  tool_calls?: ToolCall[];
}

export interface ToolCall {
  name: string;
  args: Record<string, unknown>;
  result?: string;
  success?: boolean;
}

export interface SendDMRequest {
  recipient: string;
  message: string;
}

export interface SetupStatus {
  has_nsec: boolean;
  has_npub: boolean;
  bunker_connected: boolean;
  qr_data: string | null;
  bunker_url: string | null;
}

export interface StartupItem {
  name: string;
  status: "pending" | "running" | "done" | "error";
}

export interface CronJob {
  name: string;
  schedule: string;
  skill: string;
  enabled: boolean;
  last_run: string | null;
  next_run: string | null;
  status: string;
}

export interface WebSocketMessage {
  type:
    | "status"
    | "stats"
    | "session_state"
    | "relay_event"
    | "log"
    | "startup_update"
    | "message_response"
    | "tool_result"
    | "pong";
  data?: unknown;
}

export interface SendDMResponse {
  success: boolean;
  event_id?: string;
  error?: string;
}

export interface AddRelayRequest {
  url: string;
}

export interface SearchMemoryRequest {
  q: string;
}
