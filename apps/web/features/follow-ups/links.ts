import { noticeFromQuery, type QueueNotice } from "@/features/queues/notices";
import type { FollowUpQueueView } from "@/lib/api/client";

export { noticeFromQuery, type QueueNotice };

const NOTICES: Record<QueueNotice, string> = {
  contacted: "Marked contacted.",
  booked: "Visit booked.",
  changed: "This follow-up has already changed.",
  cancelled: "Follow-up cancelled.",
};

export function followUpsHref(
  view: FollowUpQueueView,
  page: number,
  notice?: QueueNotice,
): string {
  const params = new URLSearchParams();
  if (view !== "due") params.set("view", view);
  params.set("page", String(page));
  if (notice !== undefined) params.set("notice", notice);
  return `/follow-ups?${params.toString()}`;
}

export function viewFromQuery(value: string | undefined): FollowUpQueueView {
  if (value === "all") return "all";
  return "due";
}

export function noticeText(notice: QueueNotice): string {
  return NOTICES[notice];
}
