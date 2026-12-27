"use client";

import { followUpsHref } from "@/features/follow-ups/links";
import { QueueContactedButton } from "@/features/queues/contacted-button";
import type { FollowUpQueueView } from "@/lib/api/client";

export function ContactedButton({
  followUpId,
  view,
  page,
}: {
  followUpId: string;
  view: FollowUpQueueView;
  page: number;
}) {
  return (
    <QueueContactedButton
      queue="follow-ups"
      id={followUpId}
      hrefFor={(notice) => followUpsHref(view, page, notice)}
    />
  );
}
