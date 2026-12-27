"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";

import { Button } from "@/components/ui/button";
import { UNREACHABLE_MESSAGE } from "@/lib/api/errors";
import { fetchWithTimeout } from "@/lib/api/transport";

export function SignOutButton() {
  const router = useRouter();
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  async function onSignOut() {
    if (isSubmitting) return;
    setIsSubmitting(true);
    setMessage(null);
    try {
      const response = await fetchWithTimeout("/api/auth/logout", {
        method: "POST",
        credentials: "same-origin",
      });
      if (!response.ok) {
        setMessage("Something went wrong.");
        return;
      }
      router.push("/login");
      router.refresh();
    } catch {
      setMessage(UNREACHABLE_MESSAGE);
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div className="flex items-center gap-2">
      {message === null ? null : (
        <p role="alert" className="text-sm text-destructive">
          {message}
        </p>
      )}
      <Button type="button" variant="outline" disabled={isSubmitting} onClick={onSignOut}>
        Sign out
      </Button>
    </div>
  );
}
