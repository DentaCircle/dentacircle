export type QueueNotice = "contacted" | "booked" | "changed" | "cancelled";

const NOTICE_NAMES: readonly QueueNotice[] = ["contacted", "booked", "changed", "cancelled"];

export function noticeFromQuery(value: string | undefined): QueueNotice | null {
  if (value === undefined) return null;
  const match = NOTICE_NAMES.find((notice) => notice === value);
  return match ?? null;
}
