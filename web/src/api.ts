export type DevboxStatus =
  | "pending"
  | "creating"
  | "running"
  | "stopping"
  | "stopped"
  | "failed"
  | "destroying"
  | "destroyed";

export interface Devbox {
  devbox_id: string;
  engineer: string;
  region: string;
  instance_type: string;
  status: DevboxStatus;
  instance_id: string | null;
  public_ip: string | null;
  use_golden_ami: boolean;
  enable_auto_stop: boolean;
  ssh_hint: string | null;
  ssm_command: string | null;
  error: string | null;
  created_at: string;
  updated_at: string;
}

export interface CreateDevboxInput {
  devbox_id?: string;
  engineer: string;
  region: string;
  instance_type: string;
  use_golden_ami: boolean;
  enable_auto_stop: boolean;
}

/** Same-origin when UI is served by the API (port 8080). Vite dev proxies /health and /v1. */
const API_BASE = import.meta.env.VITE_API_URL ?? "";

export function apiConnectionHint(): string | null {
  if (typeof window === "undefined") return null;
  if (window.location.protocol === "file:") {
    return "Open http://localhost:8080 after running: devbox api serve";
  }
  const port = window.location.port;
  if (port === "5173") {
    return "Start the API in another terminal: devbox api serve";
  }
  if (!API_BASE && port && port !== "8080") {
    return "Run: devbox api serve — then open http://localhost:8080";
  }
  return "Run in a terminal: devbox api serve";
}

function headers(): HeadersInit {
  const h: HeadersInit = { "Content-Type": "application/json" };
  const token = localStorage.getItem("devbox_api_token");
  if (token) h["Authorization"] = `Bearer ${token}`;
  return h;
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      method,
      headers: headers(),
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    const hint = apiConnectionHint();
    throw new Error(hint ?? "Cannot reach API — is devbox api serve running?");
  }
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `Request failed (${res.status})`);
  }
  if (res.status === 204) return undefined as T;
  return res.json();
}

export async function checkHealth(): Promise<{ status: string; version: string; ui?: boolean }> {
  return request("GET", "/health");
}

export async function sshKeysStatus(): Promise<{ exists: boolean; public_key_path: string }> {
  return request("GET", "/v1/ssh-keys");
}

export async function ensureSshKeys(): Promise<{ exists: boolean; message: string }> {
  return request("POST", "/v1/ssh-keys");
}

export function listDevboxes(engineer?: string): Promise<Devbox[]> {
  const q = engineer ? `?engineer=${encodeURIComponent(engineer)}` : "";
  return request("GET", `/v1/devboxes${q}`);
}

export function getDevbox(id: string): Promise<Devbox> {
  return request("GET", `/v1/devboxes/${id}`);
}

export function createDevbox(input: CreateDevboxInput): Promise<Devbox> {
  return request("POST", "/v1/devboxes", input);
}

export function startDevbox(id: string): Promise<Devbox> {
  return request("POST", `/v1/devboxes/${id}/start`);
}

export function stopDevbox(id: string): Promise<Devbox> {
  return request("POST", `/v1/devboxes/${id}/stop`);
}

export function destroyDevbox(id: string): Promise<Devbox> {
  return request("DELETE", `/v1/devboxes/${id}`);
}
