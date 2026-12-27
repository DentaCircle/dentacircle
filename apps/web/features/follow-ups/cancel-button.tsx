"use client";

import { followUpsHref } from "@/features/follow-ups/links";
import { QueueCancelButton } from "@/features/queues/cancel-button";
import { cancelFollowUp, type FollowUpQueueView } from "@/lib/api/client";

export function CancelButton({
  followUpId,
  view,
  page,
}: {
  followUpId: string;
  view: FollowUpQueueView;
  page: number;
}) {
  return (
    <QueueCancelButton
      label="Cancel follow-up"
      question="Cancel this follow-up? This cannot be undone."
      cancel={() => cancelFollowUp(followUpId)}
      hrefFor={(notice) => followUpsHref(view, page, notice)}
    />
  );
}
