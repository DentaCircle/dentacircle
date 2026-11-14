import { apiBaseUrl } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
import { fetchWithTimeout, readJson } from "@/lib/api/transport";

export type Report = components["schemas"]["Report"];
export type Filters = { from?: string; to?: string; group_by?: string };
export type Result = { kind: "ok"; report: Report } | { kind: "invalid" } | { kind: "unavailable" };
const statuses = ["scheduled", "arrived", "in_progress", "completed", "cancelled", "no_show"] as const;

function record(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}
function metrics(value: unknown): boolean {
  if (!record(value) || !record(value.status_counts)) return false;
  const counts = value.status_counts;
  return ["appointments", "footfall", "unique_attended_patients", "new_patients", "returning_patients"].every((key) => Number.isSafeInteger(value[key]) && (value[key] as number) >= 0)
    && statuses.every((key) => Number.isSafeInteger(counts[key]) && (counts[key] as number) >= 0);
}
function isReport(value: unknown): value is Report {
  return record(value) && typeof value.from === "string" && typeof value.to === "string"
    && typeof value.today === "string" && typeof value.timezone === "string"
    && ["day", "week", "month"].includes(String(value.group_by)) && metrics(value.summary)
    && Array.isArray(value.buckets) && value.buckets.every((b: unknown) => record(b) && typeof b.from === "string" && typeof b.to === "string" && metrics(b));
}
export async function getAnalytics(cookie: string, filters: Filters): Promise<Result> {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) if (value !== undefined) params.set(key, value);
  try {
    const response = await fetchWithTimeout(`${apiBaseUrl()}/analytics/appointments?${params}`, { headers: { cookie }, cache: "no-store" });
    if (response.status === 422) return { kind: "invalid" };
    if (!response.ok) return { kind: "unavailable" };
    const data = await readJson(response);
    return isReport(data) ? { kind: "ok", report: data } : { kind: "unavailable" };
  } catch { return { kind: "unavailable" }; }
}
