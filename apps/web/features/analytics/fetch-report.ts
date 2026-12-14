import { apiBaseUrl } from "@/lib/api/client";
import { fetchWithTimeout, readJson } from "@/lib/api/transport";

export type Filters = { from?: string; to?: string; group_by?: string };
export type ReportResult<T> = { kind: "ok"; report: T } | { kind: "invalid" } | { kind: "unavailable" };

const GROUPS = ["day", "week", "month"];
const ANALYTICS_ROLES = ["receptionist", "clinician", "clinic_admin"];

/** The API decides access; this only avoids a request that would be refused. */
export function canReadAnalytics(roles: readonly string[]): boolean {
  return roles.some((role) => ANALYTICS_ROLES.includes(role));
}

/**
 * Reads one analytics report. A 422 is "invalid"; any other failure, or a body that fails
 * the caller's check, is "unavailable", so wrong or stale counts are never shown.
 */
export async function fetchReport<T>(
  path: string,
  cookie: string,
  filters: Filters,
  isReport: (value: unknown) => value is T,
): Promise<ReportResult<T>> {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) {
    if (value !== undefined) params.set(key, value);
  }
  try {
    const response = await fetchWithTimeout(`${apiBaseUrl()}${path}?${params}`, {
      headers: { cookie },
      cache: "no-store",
    });
    if (response.status === 422) return { kind: "invalid" };
    if (!response.ok) return { kind: "unavailable" };
    const data = await readJson(response);
    return isReport(data) ? { kind: "ok", report: data } : { kind: "unavailable" };
  } catch {
    return { kind: "unavailable" };
  }
}

/** The range fields every analytics report shares. */
export function hasRange(value: Record<string, unknown>): boolean {
  return (
    typeof value.from === "string" &&
    typeof value.to === "string" &&
    typeof value.today === "string" &&
    typeof value.timezone === "string" &&
    GROUPS.includes(String(value.group_by))
  );
}

export function hasCounts(value: unknown, keys: readonly string[]): boolean {
  return isObject(value) && keys.every((key) => isCount(value[key]));
}

export function isCount(value: unknown): boolean {
  return Number.isSafeInteger(value) && (value as number) >= 0;
}

export function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}
