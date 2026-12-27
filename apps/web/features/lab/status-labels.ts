import type { LabWorkStatus } from "@/lib/api/client";

export const LAB_STATUS_LABELS: Record<LabWorkStatus, string> = {
  pending: "Pending",
  ready: "Ready",
  collected: "Collected",
  cancelled: "Cancelled",
};
