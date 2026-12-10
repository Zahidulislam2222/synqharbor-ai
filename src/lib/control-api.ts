import { control } from "@/config/control";

export class ApiError extends Error {
  constructor(public readonly code: string, public readonly status: number) { super(code); }
}

// A wrong password or code during a step-up check (two-step setup, turning it
// off, or the code step of a pending sign-in) is refused with 401 while the
// session itself stays valid. Every other 401, including codes this client does
// not know, means the session is gone. `live` is true for a signed-in or pending
// second-factor session.
const STEP_UP_FAILURES: ReadonlySet<string> = new Set(["invalid_credentials", "invalid_code"]);

export function endsSession(reason: unknown, live: boolean): boolean {
  if (!(reason instanceof ApiError) || reason.status !== 401) return false;
  return !(live && STEP_UP_FAILURES.has(reason.code));
}

export async function request<T>(path: string, csrf: string, body?: unknown, method?: string): Promise<T> {
  let response: Response;
  const verb = method ?? (body === undefined ? "GET" : "POST");
  const headers: Record<string, string> = verb === "GET" ? {} : { "X-CSRF-Token": csrf };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  try {
    response = await fetch(control.apiPrefix + path, {
      method: verb,
      credentials: "same-origin", cache: "no-store",
      signal: AbortSignal.timeout(control.requestTimeoutMilliseconds),
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch { throw new ApiError("unavailable", 0); }
  if (!response.ok) {
    const error = await response.json().catch(() => ({})) as { detail?: { code?: string } };
    throw new ApiError(error.detail?.code ?? "unavailable", response.status);
  }
  if (response.status === 204) return undefined as T;
  try { return await response.json() as T; }
  catch { throw new ApiError("unavailable", 0); }
}

/** Sends a file's raw bytes; the server validates name, type, content and quotas. */
export async function uploadFile<T>(path: string, csrf: string, file: File): Promise<T> {
  let response: Response;
  try {
    response = await fetch(control.apiPrefix + path + "?name=" + encodeURIComponent(file.name), {
      method: "POST", credentials: "same-origin", cache: "no-store",
      signal: AbortSignal.timeout(control.uploadTimeoutMilliseconds),
      headers: { "Content-Type": "application/octet-stream", "X-CSRF-Token": csrf }, body: file,
    });
  } catch { throw new ApiError("unavailable", 0); }
  if (!response.ok) {
    const error = await response.json().catch(() => ({})) as { detail?: { code?: string } };
    throw new ApiError(error.detail?.code ?? "unavailable", response.status);
  }
  return await response.json() as T;
}

export interface Person { id: string; name: string; email: string; mfa_enabled?: boolean }
export interface AccountSession { id: string; created_at: number | null; expires_at: number; client: string | null; current: boolean }
export interface SessionResponse { user: Person | null; csrf: string; mfa_required?: boolean }
export interface WorkspaceRecord { id: string; name: string; role: string }
export interface ControlTask {
  id: string; title: string; description: string; criteria: string[]; status: string;
  version: number; revision: number; content_hash: string | null; artifact_id: string | null;
  clientApproved: boolean; developerApproved: boolean;
}
export interface WorkspaceState {
  workspace: WorkspaceRecord; tasks: ControlTask[];
  members: { id: string; name: string; role: string }[];
  messages: { id: string; name: string; text: string }[];
  activity: { id: string; action: string; actor: string }[];
}
export interface RepositoryScope { target: string; profile: string; name: string; specification: string; files: string[] }
export interface SourceRecord { id: string; name: string; text: string; content_hash: string }
export interface RemovedSource { id: string; name: string; created_at: number }
export interface RunRecord {
  id: string; task_id: string; status: string; mode: string; attempt: number;
  error_code: string | null; evidence: Record<string, unknown>;
  events: { sequence: number; action: string }[];
}
export interface Receipt { id: string; task_id: string; content_hash: string; destination: string;
  release: { status: string; error_code: string | null; receipt: Record<string, unknown>;
    review_status?: string | null } | null }
export interface Capabilities {
  inference_configured: boolean; runner_configured: boolean;
  fixtures: { id: string; name: string; specification: string }[];
}

const GITHUB_PULL = /^https:\/\/github\.com\/[\w.-]+\/[\w.-]+\/pull\/\d+$/;

/** Only links GitHub itself issued for a delivery's review branch are shown as links. */
export function pullRequestUrl(item: Receipt): string | undefined {
  const pull = item.release?.receipt?.pull_request as { url?: unknown } | null | undefined;
  const url = typeof pull?.url === "string" ? pull.url : "";
  return GITHUB_PULL.test(url) ? url : undefined;
}
