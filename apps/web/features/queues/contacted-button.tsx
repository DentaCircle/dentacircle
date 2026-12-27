"use client";

import { useRef, useState } from "react";
import { useRouter } from "next/navigation";

import { Button } from "@/components/ui/button";
import {
  contactedFailureMessage,
  markContacted,
  type ContactedQueue,
} from "@/features/contacted/mark-contacted";
import type { QueueNotice } from "@/features/queues/notices";

type QueueContactedButtonProps = {
  queue: ContactedQueue;
  id: string;
  hrefFor: (notice: QueueNotice) => string;
  variant?: "outline";
};

/** The "Mark contacted" button of a queue row. It goes back to the queue with a notice. */
export function QueueContactedButton({ queue, id, hrefFor, variant }: QueueContactedButtonProps) {
  const router = useRouter();
  const isSubmittingRef = useRef(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  async function onClick() {
    if (isSubmittingRef.current) return;
    isSubmittingRef.current = true;
    setIsSubmitting(true);
    setMessage(null);
    const outcome = await markContacted(queue, id);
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
    router.push(hrefFor(notice));
    router.refresh();
  }

  return (
    <span className="inline-flex flex-wrap items-center gap-2">
      <Button type="button" variant={variant} onClick={onClick} disabled={isSubmitting}>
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
