import { apiBaseUrl } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
import { fetchWithTimeout, readJson } from "@/lib/api/transport";

export type Report = components["schemas"]["Report"];
export type Filters = { from?: string; to?: string; group_by?: string };
export type Result =
  | { kind: "ok"; report: Report }
  | { kind: "invalid" }
  | { kind: "unavailable" };

const COUNT_FIELDS = [
  "appointments",
  "footfall",
  "unique_attended_patients",
  "new_patients",
  "returning_patients",
] as const;
const STATUSES = ["scheduled", "arrived", "in_progress", "completed", "cancelled", "no_show"] as const;
const GROUPS = ["day", "week", "month"];

export async function getAnalytics(cookie: string, filters: Filters): Promise<Result> {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) {
    if (value !== undefined) params.set(key, value);
  }
  try {
    const response = await fetchWithTimeout(`${apiBaseUrl()}/analytics/appointments?${params}`, {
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

// The response is checked before use, so a malformed body shows "unavailable", never wrong counts.
function isReport(value: unknown): value is Report {
  return (
    isObject(value) &&
    typeof value.from === "string" &&
    typeof value.to === "string" &&
    typeof value.today === "string" &&
    typeof value.timezone === "string" &&
    GROUPS.includes(String(value.group_by)) &&
    hasMetrics(value.summary) &&
    Array.isArray(value.buckets) &&
    value.buckets.every(isBucket)
  );
}

function isBucket(value: unknown): boolean {
  return isObject(value) && typeof value.from === "string" && typeof value.to === "string" && hasMetrics(value);
}

function hasMetrics(value: unknown): boolean {
  if (!isObject(value) || !isObject(value.status_counts)) return false;
  const counts = value.status_counts;
  return COUNT_FIELDS.every((key) => isCount(value[key])) && STATUSES.every((key) => isCount(counts[key]));
}

function isCount(value: unknown): boolean {
  return Number.isSafeInteger(value) && (value as number) >= 0;
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}
