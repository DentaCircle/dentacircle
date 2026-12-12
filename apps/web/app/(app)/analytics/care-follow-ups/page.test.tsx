import { render, screen } from "@testing-library/react";
import { beforeEach, expect, test, vi } from "vitest";
import CareAnalyticsPage from "@/app/(app)/analytics/care-follow-ups/page";
import AnalyticsPage from "@/app/(app)/analytics/page";
import { requireUser } from "@/features/auth/current-user";
import { getAnalytics } from "@/features/analytics/client";
import { getCareAnalytics, type CareReport } from "@/features/analytics/care-client";

vi.mock("@/features/auth/current-user", () => ({ requireUser: vi.fn() }));
vi.mock("@/features/patients/session", () => ({
  sessionCookieHeader: vi.fn().mockResolvedValue("dc_session=synthetic"),
}));
vi.mock("@/features/analytics/client", () => ({ getAnalytics: vi.fn() }));
vi.mock("@/features/analytics/care-client", async (original) => ({
  ...(await original<typeof import("@/features/analytics/care-client")>()),
  getCareAnalytics: vi.fn(),
}));

const user = {
  id: "synthetic",
  email: "synthetic@x.test",
  full_name: "Synthetic User",
  roles: ["receptionist"],
  clinic: { id: "synthetic", name: "Synthetic Clinic" },
};
const care = { added: 0, started: 0, completed: 0, cancelled: 0 };
const followUps = { opened: 0, contacted: 0, booked: 0, returned: 0, completed: 0, cancelled: 0 };
const report: CareReport = {
  from: "2026-01-01",
  to: "2026-01-31",
  today: "2026-02-01",
  timezone: "UTC",
  group_by: "week",
  open_care: { planned: 2, started: 1, patients: 2 },
  summary: { care, follow_ups: followUps },
  buckets: [{ from: "2026-01-01", to: "2026-01-04", care, follow_ups: followUps }],
};

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(requireUser).mockResolvedValue(user);
});

test("refuses unsupported roles without reading analytics", async () => {
  for (const roles of [["inventory_admin"], []]) {
    vi.mocked(requireUser).mockResolvedValue({ ...user, roles });
    const { unmount } = render(await CareAnalyticsPage({ searchParams: Promise.resolve({}) }));
    expect(screen.getByRole("alert")).toHaveTextContent("do not have access");
    unmount();
  }
  expect(getCareAnalytics).not.toHaveBeenCalled();
});

test("mixed roles may read, and URL filters reach the API and the form", async () => {
  vi.mocked(requireUser).mockResolvedValue({ ...user, roles: ["inventory_admin", "clinician"] });
  vi.mocked(getCareAnalytics).mockResolvedValue({ kind: "ok", report });
  const filters = { from: "2026-01-01", to: "2026-01-31", group_by: "week" };

  render(await CareAnalyticsPage({ searchParams: Promise.resolve(filters) }));

  expect(getCareAnalytics).toHaveBeenCalledWith("dc_session=synthetic", filters);
  expect(screen.getByLabelText("Group by")).toHaveValue("week");
  expect(screen.getByLabelText("From")).toHaveValue("2026-01-01");
  expect(screen.getByRole("heading", { name: "Open care now" })).toBeInTheDocument();
  expect(screen.getByRole("table")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Appointment analytics" })).toHaveAttribute("href", "/analytics");
  expect(screen.getByRole("button", { name: "Apply" }).closest("form")).toHaveAttribute(
    "action",
    "/analytics/care-follow-ups",
  );
});

test("default filters show the report's own range and daily grouping", async () => {
  vi.mocked(getCareAnalytics).mockResolvedValue({ kind: "ok", report });

  render(await CareAnalyticsPage({ searchParams: Promise.resolve({}) }));

  expect(getCareAnalytics).toHaveBeenCalledWith("dc_session=synthetic", {});
  expect(screen.getByLabelText("From")).toHaveValue("2026-01-01");
  expect(screen.getByLabelText("To")).toHaveValue("2026-01-31");
  expect(screen.getByLabelText("Group by")).toHaveValue("day");
});

test("invalid filters show feedback and no counts", async () => {
  vi.mocked(getCareAnalytics).mockResolvedValue({ kind: "invalid" });

  render(await CareAnalyticsPage({ searchParams: Promise.resolve({ from: "2026-01-01" }) }));

  expect(screen.getByRole("alert")).toHaveTextContent("Choose both dates");
  expect(screen.queryByRole("table")).not.toBeInTheDocument();
  expect(screen.queryByText("Open care now")).not.toBeInTheDocument();
});

test("unavailable reports offer retry without showing counts", async () => {
  vi.mocked(getCareAnalytics).mockResolvedValue({ kind: "unavailable" });

  render(await CareAnalyticsPage({ searchParams: Promise.resolve({ group_by: "month" }) }));

  expect(screen.getByRole("alert")).toHaveTextContent("unavailable");
  expect(screen.getByRole("link", { name: "Retry" })).toHaveAttribute(
    "href",
    "/analytics/care-follow-ups?group_by=month",
  );
  expect(screen.queryByRole("table")).not.toBeInTheDocument();
  expect(screen.queryByText("Open care now")).not.toBeInTheDocument();
});

test("each render reads current values", async () => {
  vi.mocked(getCareAnalytics)
    .mockResolvedValueOnce({ kind: "ok", report })
    .mockResolvedValueOnce({ kind: "ok", report: { ...report, open_care: { planned: 9, started: 1, patients: 3 } } });

  const first = render(await CareAnalyticsPage({ searchParams: Promise.resolve({}) }));
  expect(screen.getByText("Care items planned now").nextSibling).toHaveTextContent("2");
  first.unmount();
  render(await CareAnalyticsPage({ searchParams: Promise.resolve({}) }));

  expect(getCareAnalytics).toHaveBeenCalledTimes(2);
  expect(screen.getByText("Care items planned now").nextSibling).toHaveTextContent("9");
});

test("the appointment analytics page links to care and follow-up analytics", async () => {
  vi.mocked(getAnalytics).mockResolvedValue({ kind: "unavailable" });

  render(await AnalyticsPage({ searchParams: Promise.resolve({}) }));

  expect(screen.getByRole("link", { name: "Care and follow-up analytics" })).toHaveAttribute(
    "href",
    "/analytics/care-follow-ups",
  );
});
