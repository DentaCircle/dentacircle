import { afterEach, expect, test, vi } from "vitest";
import { getCareAnalytics } from "@/features/analytics/care-client";

const care = { added: 0, started: 0, completed: 0, cancelled: 0 };
const followUps = { opened: 0, contacted: 0, booked: 0, returned: 0, completed: 0, cancelled: 0 };
const report = {
  from: "2026-01-01",
  to: "2026-01-01",
  today: "2026-01-02",
  timezone: "UTC",
  group_by: "day",
  open_care: { planned: 1, started: 0, patients: 1 },
  summary: { care, follow_ups: followUps },
  buckets: [{ from: "2026-01-01", to: "2026-01-01", care, follow_ups: followUps }],
};

afterEach(() => vi.unstubAllGlobals());

function respond(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status });
}

test("forwards exact filters and session with bounded transport", async () => {
  const fetcher = vi.fn().mockResolvedValue(respond(report));
  vi.stubGlobal("fetch", fetcher);

  const result = await getCareAnalytics("dc_session=synthetic", {
    from: "2026-01-01",
    to: "2026-01-01",
    group_by: "month",
  });

  expect(result).toEqual({ kind: "ok", report });
  const [url, options] = fetcher.mock.calls[0];
  expect(url).toContain("/analytics/care-follow-ups?from=2026-01-01&to=2026-01-01&group_by=month");
  expect(options.headers.cookie).toBe("dc_session=synthetic");
  expect(options.cache).toBe("no-store");
  expect(options.signal).toBeInstanceOf(AbortSignal);
});

test("sends no parameters for the default range", async () => {
  const fetcher = vi.fn().mockResolvedValue(respond(report));
  vi.stubGlobal("fetch", fetcher);

  await getCareAnalytics("", {});

  expect(fetcher.mock.calls[0][0]).toMatch(/\/analytics\/care-follow-ups\?$/);
});

test("never presents invalid, failed or malformed responses as a report", async () => {
  const bad = [
    { ...report, open_care: { planned: 1, started: 0 } },
    { ...report, summary: { care, follow_ups: { ...followUps, returned: -1 } } },
    { ...report, buckets: [{ from: "2026-01-01", care, follow_ups: followUps }] },
    { ...report, group_by: "year" },
  ];
  const fetcher = vi
    .fn()
    .mockResolvedValueOnce(new Response(null, { status: 422 }))
    .mockResolvedValueOnce(new Response(null, { status: 500 }))
    .mockRejectedValueOnce(new Error("offline"));
  for (const body of bad) fetcher.mockResolvedValueOnce(respond(body));
  vi.stubGlobal("fetch", fetcher);

  expect((await getCareAnalytics("", {})).kind).toBe("invalid");
  expect((await getCareAnalytics("", {})).kind).toBe("unavailable");
  expect((await getCareAnalytics("", {})).kind).toBe("unavailable");
  for (let index = 0; index < bad.length; index += 1) {
    expect((await getCareAnalytics("", {})).kind).toBe("unavailable");
  }
});
