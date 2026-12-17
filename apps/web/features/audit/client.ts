import type { components } from "@/lib/api/schema";

export type AuditItem = components["schemas"]["AuditItem"];
export type AuditPage = components["schemas"]["AuditPage"];
export type AuditFilters = { from?: string; to?: string; entity_type?: string; action?: string };
export type AuditResult =
  | { kind: "ok"; page: AuditPage }
  | { kind: "invalid" }
  | { kind: "forbidden" }
  | { kind: "unavailable" };

const FILTER_KEYS = ["from", "to", "entity_type", "action"] as const;
const REQUEST_TIMEOUT_MS = 10_000;

/** The API decides access; this only avoids a request that would be refused. */
export function canReadAudit(roles: readonly string[]): boolean {
  return roles.includes("clinic_admin");
}

/** Keeps only the known, non-empty filters, so a blank form field means "no filter". */
export function cleanFilters(raw: Record<string, string | string[] | undefined>): AuditFilters {
  const filters: AuditFilters = {};
  for (const key of FILTER_KEYS) {
    const value = raw[key];
    if (typeof value === "string" && value !== "") filters[key] = value;
  }
  return filters;
}

export function auditQuery(filters: AuditFilters, cursor: string | null): string {
  const params = new URLSearchParams();
  for (const key of FILTER_KEYS) {
    const value = filters[key];
    if (value !== undefined && value !== "") params.set(key, value);
  }
  if (cursor !== null) params.set("cursor", cursor);
  return params.toString();
}

/** Reads one page through the same-origin `/api` proxy. Errors never carry the response text. */
export async function fetchAuditPage(filters: AuditFilters, cursor: string | null): Promise<AuditResult> {
  const query = auditQuery(filters, cursor);
  try {
    const response = await fetch(`/api/audit-events${query === "" ? "" : `?${query}`}`, {
      cache: "no-store",
      signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
    });
    if (response.status === 422) return { kind: "invalid" };
    if (response.status === 403) return { kind: "forbidden" };
    if (!response.ok) return { kind: "unavailable" };
    const data: unknown = await response.json().catch(() => null);
    return isAuditPage(data) ? { kind: "ok", page: data } : { kind: "unavailable" };
  } catch {
    return { kind: "unavailable" };
  }
}

function isAuditPage(value: unknown): value is AuditPage {
  if (!isObject(value) || !Array.isArray(value.items)) return false;
  if (value.next_cursor !== null && typeof value.next_cursor !== "string") return false;
  return value.items.every(isAuditItem);
}

function isAuditItem(value: unknown): boolean {
  return (
    isObject(value) &&
    typeof value.id === "string" &&
    typeof value.occurred_at === "string" &&
    typeof value.entity_type === "string" &&
    typeof value.entity_id === "string" &&
    typeof value.action === "string" &&
    Array.isArray(value.changed_fields) &&
    isObject(value.actor) &&
    (value.actor.kind === "whatsapp" || (value.actor.kind === "staff" && typeof value.actor.name === "string"))
  );
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}
