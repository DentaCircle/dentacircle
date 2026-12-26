import { Badge } from "@/components/ui/badge";
import type { FollowUp, FollowUpStatus } from "@/lib/api/client";
import { formatDueOn } from "@/lib/dates";

const STATUS_LABELS: Record<FollowUpStatus, string> = {
  scheduled: "Scheduled",
  contacted: "Contacted",
  booked: "Booked",
};

export function FollowUpLine({ followUp }: { followUp: FollowUp }) {
  return (
    <p className="flex flex-wrap items-center gap-2">
      <span>Follow-up due {formatDueOn(followUp.due_on)}</span>
      <Badge>{STATUS_LABELS[followUp.status]}</Badge>
    </p>
  );
}
