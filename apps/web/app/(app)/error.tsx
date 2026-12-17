"use client";

import { useTransition } from "react";
import { useRouter } from "next/navigation";

import { Button } from "@/components/ui/button";

type WorkspaceErrorProps = {
  error: Error & { digest?: string };
  reset: () => void;
};

/**
 * Shown inside the app shell when a workspace page fails, so navigation stays usable.
 * The error's message and digest are never shown. Failures in the layout itself, such as
 * the session lookup, reach the root app/error.tsx instead.
 */
export default function WorkspaceError({ reset }: WorkspaceErrorProps) {
  const router = useRouter();
  const [isRetrying, startTransition] = useTransition();

  function tryAgain() {
    // reset() alone re-renders only this client boundary. refresh() fetches the server
    // components again, and the transition applies both together.
    startTransition(() => {
      router.refresh();
      reset();
    });
  }

  return (
    <section className="space-y-3">
      <h1 className="text-2xl font-semibold">Something went wrong</h1>
      <p>This page could not be shown. The rest of the workspace still works.</p>
      <Button type="button" onClick={tryAgain} disabled={isRetrying}>
        Try again
      </Button>
    </section>
  );
}
