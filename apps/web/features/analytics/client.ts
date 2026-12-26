import type { components } from "@/lib/api/schema";
import {
  fetchReport,
  hasCounts,
  hasRange,
  type Filters,
  type ReportResult,
} from "@/features/analytics/fetch-report";
import { isObject } from "@/lib/is-object";

export type { Filters };
export type Report = components["schemas"]["Report"];
export type Result = ReportResult<Report>;

const COUNT_FIELDS = [
  "appointments",
  "footfall",
  "unique_attended_patients",
  "new_patients",
  "returning_patients",
] as const;
const STATUSES = ["scheduled", "arrived", "in_progress", "completed", "cancelled", "no_show"] as const;

export async function getAnalytics(cookie: string, filters: Filters): Promise<Result> {
  return fetchReport("/analytics/appointments", cookie, filters, isReport);
}

// The response is checked before use, so a malformed body shows "unavailable", never wrong counts.
function isReport(value: unknown): value is Report {
  return (
    isObject(value) &&
    hasRange(value) &&
    hasMetrics(value.summary) &&
    Array.isArray(value.buckets) &&
    value.buckets.every(isBucket)
  );
}

function isBucket(value: unknown): boolean {
  return isObject(value) && typeof value.from === "string" && typeof value.to === "string" && hasMetrics(value);
}

function hasMetrics(value: unknown): boolean {
  return isObject(value) && hasCounts(value, COUNT_FIELDS) && hasCounts(value.status_counts, STATUSES);
}
