import type { components } from "@/lib/api/schema";
import { fetchWithTimeout } from "@/lib/api/transport";

type Connection = components["schemas"]["ConnectionBody"];

const DISCONNECTED: Connection = { status: "disconnected", can_send_text: false };

/**
 * Reads the WhatsApp gateway status. A hung gateway can hold this request past the shared
 * timeout, so a failure reads as "disconnected", as the API reports it, and never rejects:
 * the patient and message data loaded beside it stays on screen.
 */
export async function fetchConnection(): Promise<Connection> {
  try {
    const response = await fetchWithTimeout("/api/messaging/connection", { cache: "no-store" });
    return response.ok ? await response.json() as Connection : DISCONNECTED;
  } catch {
    return DISCONNECTED;
  }
}
