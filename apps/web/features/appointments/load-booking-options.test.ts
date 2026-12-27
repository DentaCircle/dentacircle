import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { loadBookingOptions } from "@/features/appointments/load-booking-options";
import { getClinicDay, listAppointmentTypes, listClinicians } from "@/lib/api/client";

vi.mock("@/lib/api/client", () => ({
  getClinicDay: vi.fn(),
  listAppointmentTypes: vi.fn(),
  listClinicians: vi.fn(),
}));

const FAILURE = { ok: false as const, error: { kind: "network" as const, message: "" } };

function answer(rows: { clinicians?: object[]; types?: object[]; timezone?: string }) {
  const { clinicians = [{ id: "c1", full_name: "Sample Clinician" }], types = [{ id: "t1", name: "Cleaning" }] } = rows;
  vi.mocked(listClinicians).mockResolvedValue({ ok: true, data: clinicians } as Awaited<ReturnType<typeof listClinicians>>);
  vi.mocked(listAppointmentTypes).mockResolvedValue({ ok: true, data: types } as Awaited<ReturnType<typeof listAppointmentTypes>>);
  vi.mocked(getClinicDay).mockResolvedValue({
    ok: true,
    data: { timezone: rows.timezone ?? "Asia/Kolkata" },
  } as Awaited<ReturnType<typeof getClinicDay>>);
}

beforeEach(() => {
  vi.clearAllMocks();
  vi.useFakeTimers();
  vi.setSystemTime(new Date("2026-01-05T20:00:00Z"));
});

afterEach(() => {
  vi.useRealTimers();
});

test("ready gives the choices and the clinic's own date", async () => {
  answer({});
  expect(await loadBookingOptions("dc_session=x")).toEqual({
    status: "ready",
    clinicians: [{ id: "c1", label: "Sample Clinician" }],
    types: [{ id: "t1", label: "Cleaning" }],
    today: "2026-01-06",
  });
  expect(listClinicians).toHaveBeenCalledWith("dc_session=x");
  expect(listAppointmentTypes).toHaveBeenCalledWith("dc_session=x");
  expect(getClinicDay).toHaveBeenCalledWith("dc_session=x");
});

test.each([
  { name: "clinicians", fail: () => vi.mocked(listClinicians).mockResolvedValue(FAILURE) },
  { name: "types", fail: () => vi.mocked(listAppointmentTypes).mockResolvedValue(FAILURE) },
  { name: "clinic day", fail: () => vi.mocked(getClinicDay).mockResolvedValue(FAILURE) },
])("a failed request for $name is an error, even when a list is empty", async ({ fail }) => {
  answer({ clinicians: [], types: [] });
  fail();
  expect(await loadBookingOptions("")).toEqual({ status: "error" });
});

test("no clinicians is reported before no types", async () => {
  answer({ clinicians: [], types: [] });
  expect(await loadBookingOptions("")).toEqual({ status: "no-clinicians" });
});

test("no types is reported before a timezone that cannot be read", async () => {
  answer({ types: [], timezone: "Not/AZone" });
  expect(await loadBookingOptions("")).toEqual({ status: "no-types" });
});

test("a timezone that cannot be read is an error", async () => {
  answer({ timezone: "Not/AZone" });
  expect(await loadBookingOptions("")).toEqual({ status: "error" });
});
