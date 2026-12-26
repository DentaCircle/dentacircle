"use client";

import { QueueContactedButton } from "@/features/queues/contacted-button";
import { recallsHref } from "@/features/recalls/links";
import type { RecallQueueView } from "@/lib/api/client";

export function ContactedButton({
  recallId,
  view,
  page,
}: {
  recallId: string;
  view: RecallQueueView;
  page: number;
}) {
  return (
    <QueueContactedButton
      queue="recalls"
      id={recallId}
      hrefFor={(notice) => recallsHref(view, page, notice)}
      variant="outline"
    />
  );
}
