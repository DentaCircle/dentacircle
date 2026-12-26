import type { ApiResult } from "@/lib/api/errors";
import { isRecord, numberField } from "@/lib/api/parse";
import { cookieHeaders, getJson } from "@/lib/api/requests";
import type { components } from "@/lib/api/schema";

// The dashboard needs the authoritative total, even when the list has more pages.
export type ReminderTotal = Pick<components["schemas"]["ReminderList"], "total">;

export function listReminderTotal(cookieHeader: string): Promise<ApiResult<ReminderTotal>> {
  return getJson("/reminders?view=due&page=1", (value) => {
    if (!isRecord(value) || !Array.isArray(value.items)) return null;
    const total = numberField(value, "total");
    return total === null || !Number.isSafeInteger(total) || total < 0 ? null : { total };
  }, cookieHeaders(cookieHeader));
}
