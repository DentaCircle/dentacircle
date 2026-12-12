import { render, screen, within } from "@testing-library/react";
import { expect, test } from "vitest";
import { AnalyticsReport } from "@/features/analytics/report";
import type { Report } from "@/features/analytics/client";

const metrics = {
  appointments: 1,
  status_counts: { scheduled: 0, arrived: 0, in_progress: 0, completed: 1, cancelled: 0, no_show: 0 },
  footfall: 1,
  unique_attended_patients: 1,
  new_patients: 1,
  returning_patients: 0,
};
const report: Report = {
  from: "2026-01-01",
  to: "2026-01-01",
  today: "2026-01-02",
  timezone: "UTC",
  group_by: "day",
  summary: metrics,
  buckets: [{ from: "2026-01-01", to: "2026-01-01", ...metrics }],
};

test("shows all metrics and explains recorded attendance and bucket counts", () => {
  render(<AnalyticsReport report={report} />);

  expect(screen.getByText(/first recorded attendance/)).toBeInTheDocument();
  expect(screen.getByText(/Patient counts across periods must not be summed/)).toBeInTheDocument();
  expect(screen.getByRole("region", { name: "Period details table, scroll horizontally" })).toHaveAttribute(
    "tabindex",
    "0",
  );
  const table = screen.getByRole("table");
  expect(within(table).getByRole("columnheader", { name: "Cancelled" })).toBeInTheDocument();
  expect(within(table).getByRole("rowheader", { name: "2026-01-01" })).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: /trend/i })).toBeInTheDocument();
});

test("shows an honest empty report", () => {
  render(<AnalyticsReport report={{ ...report, summary: { ...metrics, appointments: 0 } }} />);

  expect(screen.getByText("No appointments in this range.")).toBeInTheDocument();
});
