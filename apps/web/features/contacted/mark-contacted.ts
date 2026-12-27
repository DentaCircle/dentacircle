import { parseErrorBody, UNREACHABLE_MESSAGE } from "@/lib/api/errors";
import { fetchWithTimeout, readJson } from "@/lib/api/transport";

/** The queues that can mark a row contacted. Each is also its API path segment. */
export type ContactedQueue = "follow-ups" | "recalls";

/**
 * What a contacted attempt means to staff. `contacted` and `changed` send the button back to
 * its queue; the others stay on the page with fixed copy from `contactedFailureMessage`.
 */
export type ContactedOutcome =
  | "contacted"
  | "changed"
  | "patient_inactive"
  | "forbidden"
  | "unreachable"
  | "failed";

export type ContactedFailure = Exclude<ContactedOutcome, "contacted" | "changed">;

const FAILURE_MESSAGES: Record<ContactedFailure, string> = {
  patient_inactive: "This patient is inactive.",
  forbidden: "You do not have access.",
  unreachable: UNREACHABLE_MESSAGE,
  failed: "Something went wrong.",
};

/**
 * Sends one bounded POST with no body. A timeout or dropped connection is `unreachable`: the
 * request may still have committed, so nothing here retries or assumes it did not.
 */
export async function markContacted(queue: ContactedQueue, id: string): Promise<ContactedOutcome> {
  let response: Response;
  try {
    response = await fetchWithTimeout(`/api/${queue}/${encodeURIComponent(id)}/contacted`, {
      method: "POST",
      credentials: "same-origin",
    });
  } catch {
    return "unreachable";
  }
  if (response.ok) return "contacted";
  if (response.status === 403) return "forbidden";
  if (response.status !== 409) return "failed";
  const error = parseErrorBody(response.status, await readJson(response));
  if (error.kind !== "api") return "failed";
  if (error.code === "invalid_status") return "changed";
  if (error.code === "patient_inactive") return "patient_inactive";
  return "failed";
}

export function contactedFailureMessage(outcome: ContactedFailure): string {
  return FAILURE_MESSAGES[outcome];
}
