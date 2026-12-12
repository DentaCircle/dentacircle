import { afterEach, expect, test, vi } from "vitest";
import { getAnalytics } from "@/features/analytics/client";

const emptyMetrics = {
  appointments: 0,
  status_counts: { scheduled: 0, arrived: 0, in_progress: 0, completed: 0, cancelled: 0, no_show: 0 },
  footfall: 0,
  unique_attended_patients: 0,
  new_patients: 0,
  returning_patients: 0,
};
const emptyReport = {
  from: "2026-01-01",
  to: "2026-01-01",
  today: "2026-01-02",
  timezone: "UTC",
  group_by: "day",
  summary: emptyMetrics,
  buckets: [],
};

afterEach(() => vi.unstubAllGlobals());

test("forwards exact filters and session with bounded transport", async () => {
  const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify(emptyReport), { status: 200 }));
  vi.stubGlobal("fetch", fetcher);

  const result = await getAnalytics("dc_session=synthetic", {
    from: "2026-01-01",
    to: "2026-01-01",
    group_by: "week",
  });

  expect(result.kind).toBe("ok");
  const [url, options] = fetcher.mock.calls[0];
  expect(url).toContain("/analytics/appointments?from=2026-01-01&to=2026-01-01&group_by=week");
  expect(options.headers.cookie).toBe("dc_session=synthetic");
  expect(options.signal).toBeInstanceOf(AbortSignal);
});

test("never presents invalid or failed responses as a report", async () => {
  const fetcher = vi
    .fn()
    .mockResolvedValueOnce(new Response(null, { status: 422 }))
    .mockResolvedValueOnce(new Response("{}", { status: 200 }))
    .mockRejectedValueOnce(new Error("offline"));
  vi.stubGlobal("fetch", fetcher);

  expect((await getAnalytics("", {})).kind).toBe("invalid");
  expect((await getAnalytics("", {})).kind).toBe("unavailable");
  expect((await getAnalytics("", {})).kind).toBe("unavailable");
});
