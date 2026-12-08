import { render, screen } from "@testing-library/react";
import { beforeEach, expect, test, vi } from "vitest";
import AnalyticsPage from "@/app/(app)/analytics/page";
import { requireUser } from "@/features/auth/current-user";
import { getAnalytics } from "@/features/analytics/client";

vi.mock("@/features/auth/current-user", () => ({ requireUser: vi.fn() }));
vi.mock("@/features/patients/session", () => ({
  sessionCookieHeader: vi.fn().mockResolvedValue("dc_session=synthetic"),
}));
vi.mock("@/features/analytics/client", () => ({ getAnalytics: vi.fn() }));

const user = {
  id: "synthetic",
  email: "synthetic@x.test",
  full_name: "Synthetic User",
  roles: ["clinician"],
  clinic: { id: "synthetic", name: "Synthetic Clinic" },
};

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(requireUser).mockResolvedValue(user);
});

test("refuses unsupported roles without reading analytics", async () => {
  vi.mocked(requireUser).mockResolvedValue({ ...user, roles: ["inventory_admin"] });

  render(await AnalyticsPage({ searchParams: Promise.resolve({}) }));

  expect(screen.getByRole("alert")).toHaveTextContent("do not have access");
  expect(getAnalytics).not.toHaveBeenCalled();
});

test("forwards URL filters and shows invalid feedback", async () => {
  vi.mocked(getAnalytics).mockResolvedValue({ kind: "invalid" });
  const filters = { from: "2026-01-01", to: "2026-01-31", group_by: "week" };

  render(await AnalyticsPage({ searchParams: Promise.resolve(filters) }));

  expect(getAnalytics).toHaveBeenCalledWith("dc_session=synthetic", filters);
  expect(screen.getByRole("alert")).toHaveTextContent("Choose both dates");
  expect(screen.getByLabelText("Group by")).toHaveValue("week");
});

test("unavailable reports offer retry without showing counts", async () => {
  vi.mocked(getAnalytics).mockResolvedValue({ kind: "unavailable" });

  render(await AnalyticsPage({ searchParams: Promise.resolve({ group_by: "month" }) }));

  expect(screen.getByRole("alert")).toHaveTextContent("unavailable");
  expect(screen.getByRole("link", { name: "Retry" })).toHaveAttribute("href", "/analytics?group_by=month");
  expect(screen.queryByRole("table")).not.toBeInTheDocument();
});
