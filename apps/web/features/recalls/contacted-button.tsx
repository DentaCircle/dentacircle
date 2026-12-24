"use client";

import { useRef, useState } from "react";
import { useRouter } from "next/navigation";

import { Button } from "@/components/ui/button";
import { contactedFailureMessage, markContacted } from "@/features/contacted/mark-contacted";
import { recallsHref, type QueueNotice } from "@/features/recalls/links";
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
  const router = useRouter();
  const isSubmittingRef = useRef(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  async function onClick() {
    if (isSubmittingRef.current) return;
    isSubmittingRef.current = true;
    setIsSubmitting(true);
    setMessage(null);
    const outcome = await markContacted("recalls", recallId);
    if (outcome === "contacted" || outcome === "changed") {
      // The guard stays held: the queue reloads, and this row is replaced.
      go(outcome);
      return;
    }
    setMessage(contactedFailureMessage(outcome));
    isSubmittingRef.current = false;
    setIsSubmitting(false);
  }

  function go(notice: QueueNotice) {
    router.push(recallsHref(view, page, notice));
    router.refresh();
  }

  return (
    <span className="inline-flex flex-wrap items-center gap-2">
      <Button type="button" variant="outline" onClick={onClick} disabled={isSubmitting}>
        Mark contacted
      </Button>
      {message === null ? null : (
        <p role="alert" className="text-sm text-destructive">
          {message}
        </p>
      )}
    </span>
  );
}
