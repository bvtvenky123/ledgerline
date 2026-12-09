// Same-origin API (FastAPI serves this static export). No secrets ever live in the frontend bundle.
export type Finding = { code: string; severity: "block" | "review" | "hold" | "info"; message: string; field?: string | null; overridable: boolean };
export type Evidence = { field: string; quote: string | null; page: number; bbox: number[] | null; status: "verified" | "unverified" | "not_found" | "missing"; method: string };
export type Invoice = Record<string, unknown> & { line_items?: Array<Record<string, string | null>> };
export type Meta = { model_id?: string | null; prompt_hash?: string | null; prompt_version?: string | null; latency_ms?: number | null; input_tokens?: number | null; output_tokens?: number | null; cost_usd?: string | null; source?: string; run_ref?: string | null; error?: string | null };
export type Result = {
  status?: string; message?: string; route: string | null; route_reasons?: string[]; findings?: Finding[]; evidence?: Evidence[];
  invoice?: Invoice | null; raw_extraction?: Record<string, unknown> | null; meta?: Meta; vendor_id?: string | null; duplicate?: string | null;
  trace_id?: string | null; pipeline_latency_ms?: number | null; revalidated_after_corrections?: boolean;
};
export type InboxItem = { id: string; case_id: string | null; filename: string; media_type: string; source: string; status: string | null; message?: string | null; route: string | null; mode?: string | null; posted: boolean; last_action: string | null; vendor?: string | null; total?: string | null; currency?: string | null };
export type Detail = {
  document: { id: string; case_id: string | null; filename: string; media_type: string; source: string };
  original: Result | null; current: Result | null;
  corrections: Array<{ field: string; old_value: string | null; new_value: string | null; created_at: number }>;
  actions: Array<{ action: string; note: string; outcome: string; handling_seconds: number | null; created_at: number }>;
  posting: { id: number; idempotency_key: string; posted_by: string; posted_at: number; total: string; currency: string } | null;
  message?: string;
};

async function j<T>(r: Response): Promise<T> {
  if (!r.ok) {
    let msg = `${r.status}`;
    try { msg = (await r.json()).detail ?? msg; } catch { /* ignore */ }
    throw Object.assign(new Error(msg), { status: r.status });
  }
  return r.json() as Promise<T>;
}

export const api = {
  config: () => fetch("/api/config").then(j<Record<string, any>>),
  inbox: () => fetch("/api/documents").then(j<InboxItem[]>),
  detail: (id: string) => fetch(`/api/documents/${id}`).then(j<Detail>),
  previewUrl: (id: string) => `/api/documents/${id}/preview`,
  upload: (file: File, token?: string) => {
    const fd = new FormData();
    fd.append("file", file);
    return fetch("/api/documents", { method: "POST", body: fd, headers: token ? { "X-Live-Token": token } : {} }).then(j<Detail>);
  },
  correct: (id: string, changes: Record<string, string | null>) =>
    fetch(`/api/documents/${id}/corrections`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ changes }) }).then(j<Detail>),
  decide: (id: string, action: string, note: string, handling_seconds: number) =>
    fetch(`/api/documents/${id}/decision`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ action, note, handling_seconds }) }).then(j<Detail>),
  reset: () => fetch("/api/reset", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ confirm: true }) }).then(j<Record<string, unknown>>),
  results: () => fetch("/api/results").then(j<Record<string, any>>),
};

export const ROUTE_LABEL: Record<string, string> = {
  auto_post: "Auto-posted (simulated)", review: "Needs review", hold_bank: "Bank-change hold", duplicate: "Duplicate blocked", error: "Error",
};
export function routeVariant(r: string | null | undefined): "ok" | "warn" | "hold" | "secondary" {
  if (r === "auto_post") return "ok";
  if (r === "review") return "warn";
  if (r === "hold_bank" || r === "duplicate" || r === "error") return "hold";
  return "secondary";
}
