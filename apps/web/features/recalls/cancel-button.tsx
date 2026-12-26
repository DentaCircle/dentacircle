"use client";

import { QueueCancelButton } from "@/features/queues/cancel-button";
import { recallsHref } from "@/features/recalls/links";
import { cancelRecall, type RecallQueueView } from "@/lib/api/client";

export function CancelButton({
  recallId,
  view,
  page,
}: {
  recallId: string;
  view: RecallQueueView;
  page: number;
}) {
  return (
    <QueueCancelButton
      label="Cancel recall"
      question="Cancel this recall? This cannot be undone."
      cancel={() => cancelRecall(recallId)}
      hrefFor={(notice) => recallsHref(view, page, notice)}
    />
  );
}
