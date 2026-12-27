"use client";

import { useRef, useState } from "react";
import { useRouter } from "next/navigation";

import { Button } from "@/components/ui/button";
import type { QueueNotice } from "@/features/queues/notices";
import { type ApiResult, isForbidden, UNREACHABLE_MESSAGE } from "@/lib/api/errors";

type QueueCancelButtonProps = {
  label: string;
  question: string;
  cancel: () => Promise<ApiResult<unknown>>;
  hrefFor: (notice: QueueNotice) => string;
};

/** The cancel button of a queue row. It asks once, then goes back to the queue with a notice. */
export function QueueCancelButton({ label, question, cancel, hrefFor }: QueueCancelButtonProps) {
  const router = useRouter();
  const isSubmittingRef = useRef(false);
  const [isConfirming, setIsConfirming] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  function clearSubmissionState() {
    isSubmittingRef.current = false;
    setIsSubmitting(false);
    setIsConfirming(false);
  }

  async function onConfirm() {
    if (isSubmittingRef.current) return;
    isSubmittingRef.current = true;
    setIsSubmitting(true);
    setMessage(null);
    try {
      const result = await cancel();
      if (result.ok) {
        clearSubmissionState();
        go("cancelled");
        return;
      }
      if (
        result.error.kind === "api" &&
        result.error.status === 409 &&
        result.error.code === "invalid_status"
      ) {
        clearSubmissionState();
        go("changed");
        return;
      }
      if (result.error.kind === "api" && result.error.code === "patient_inactive") {
        setMessage("This patient is inactive.");
      } else if (isForbidden(result.error)) {
        setMessage("You do not have access.");
      } else if (result.error.kind === "network" || result.error.kind === "timeout") {
        setMessage(UNREACHABLE_MESSAGE);
      } else {
        setMessage("Something went wrong.");
      }
    } catch {
      setMessage(UNREACHABLE_MESSAGE);
    }
    isSubmittingRef.current = false;
    setIsSubmitting(false);
  }

  function go(notice: QueueNotice) {
    router.push(hrefFor(notice));
    router.refresh();
  }

  if (!isConfirming) {
    return (
      <Button type="button" variant="outline" onClick={() => setIsConfirming(true)}>
        {label}
      </Button>
    );
  }

  return (
    <span className="inline-flex flex-wrap items-center gap-2">
      <p>{question}</p>
      <Button type="button" onClick={onConfirm} disabled={isSubmitting}>
        Yes, cancel
      </Button>
      <Button type="button" variant="outline" onClick={() => setIsConfirming(false)}>
        Keep
      </Button>
      {message === null ? null : (
        <p role="alert" className="text-sm text-destructive">
          {message}
        </p>
      )}
    </span>
  );
}
