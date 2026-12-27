import type { components } from "@/lib/api/schema";
import {
  fetchReport,
  hasCounts,
  hasRange,
  type Filters,
  type ReportResult,
} from "@/features/analytics/fetch-report";
import { isObject } from "@/lib/is-object";

export type CareReport = components["schemas"]["CareFollowUpReport"];
export type CareResult = ReportResult<CareReport>;

export const CARE_STEPS = ["added", "started", "completed", "cancelled"] as const;
export const FOLLOW_UP_STEPS = ["opened", "contacted", "booked", "returned", "completed", "cancelled"] as const;
const OPEN_CARE = ["planned", "started", "patients"] as const;

export async function getCareAnalytics(cookie: string, filters: Filters): Promise<CareResult> {
  return fetchReport("/analytics/care-follow-ups", cookie, filters, isCareReport);
}

// Checked before use, so a malformed body shows "unavailable", never wrong counts.
function isCareReport(value: unknown): value is CareReport {
  return (
    isObject(value) &&
    hasRange(value) &&
    hasCounts(value.open_care, OPEN_CARE) &&
    hasSteps(value.summary) &&
    Array.isArray(value.buckets) &&
    value.buckets.every(isBucket)
  );
}

function isBucket(value: unknown): boolean {
  return isObject(value) && typeof value.from === "string" && typeof value.to === "string" && hasSteps(value);
}

function hasSteps(value: unknown): boolean {
  return isObject(value) && hasCounts(value.care, CARE_STEPS) && hasCounts(value.follow_ups, FOLLOW_UP_STEPS);
}
