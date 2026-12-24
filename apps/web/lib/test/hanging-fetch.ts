import { act } from "@testing-library/react";
import { vi } from "vitest";

/**
 * A fetch that never answers, like a hung API. It rejects with the abort reason when the
 * request's signal fires, as a browser does, so a test can drive the shared timeout with
 * fake time. A request sent without a signal stays pending forever, which the test sees.
 */
export function hangingFetch() {
  return vi.fn(
    (_input: RequestInfo | URL, init?: RequestInit) =>
      new Promise<Response>((_resolve, reject) => {
        const signal = init?.signal;
        if (!signal) return;
        signal.addEventListener("abort", () => reject(signal.reason), { once: true });
      }),
  );
}

/** Moves fake time forward and lets React settle the updates it causes. */
export async function passTime(ms: number): Promise<void> {
  await act(() => vi.advanceTimersByTimeAsync(ms));
}
