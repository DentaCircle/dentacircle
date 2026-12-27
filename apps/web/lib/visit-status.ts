import type { components } from "@/lib/api/schema";

type VisitStatus = keyof components["schemas"]["StatusCounts"];

/** What each visit status is called. The analytics columns follow this order. */
export const VISIT_STATUS_LABELS: Record<VisitStatus, string> = {
  scheduled: "Scheduled",
  arrived: "Arrived",
  in_progress: "In progress",
  completed: "Completed",
  cancelled: "Cancelled",
  no_show: "No-show",
};

const LABELS: Record<string, string> = VISIT_STATUS_LABELS;

/** The label for a status as the API sent it. An unknown status is shown as it is. */
export function visitStatusLabel(status: string): string {
  return LABELS[status] ?? status;
}
