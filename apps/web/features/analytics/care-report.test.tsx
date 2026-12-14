import { render, screen, within } from "@testing-library/react";
import { expect, test } from "vitest";
import type { CareReport } from "@/features/analytics/care-client";
import { CareAnalyticsReport } from "@/features/analytics/care-report";

const zeroCare = { added: 0, started: 0, completed: 0, cancelled: 0 };
const zeroFollowUps = { opened: 0, contacted: 0, booked: 0, returned: 0, completed: 0, cancelled: 0 };
const care = { added: 4, started: 1, completed: 3, cancelled: 2 };
const followUps = { opened: 5, contacted: 6, booked: 7, returned: 8, completed: 9, cancelled: 10 };
const report: CareReport = {
  from: "2026-02-01",
  to: "2026-02-02",
  today: "2026-02-03",
  timezone: "Asia/Kolkata",
  group_by: "day",
  open_care: { planned: 11, started: 12, patients: 13 },
  summary: { care, follow_ups: followUps },
  buckets: [
    { from: "2026-02-01", to: "2026-02-01", care, follow_ups: followUps },
    { from: "2026-02-02", to: "2026-02-02", care: zeroCare, follow_ups: zeroFollowUps },
  ],
};

test("shows open care now, definitions, summary, trend and every bucket count", () => {
  render(<CareAnalyticsReport report={report} />);

  const open = screen.getByRole("region", { name: "Open care now" });
  expect(within(open).getByText("Care items planned now").nextSibling).toHaveTextContent("11");
  expect(within(open).getByText("Care items started now").nextSibling).toHaveTextContent("12");
  expect(within(open).getByText("Patients with open care now").nextSibling).toHaveTextContent("13");
  expect(within(open).getByText(/do not change with the dates/)).toBeInTheDocument();

  expect(screen.getByText(/recorded steps/)).toBeInTheDocument();
  expect(screen.getByText(/completed can be higher than started/)).toBeInTheDocument();
  expect(screen.getByText(/one booked twice counts two bookings/)).toBeInTheDocument();
  expect(screen.getByText(/Due-date changes and recalls are not counted/)).toBeInTheDocument();
  expect(screen.queryByText(/No care or follow-up steps/)).not.toBeInTheDocument();

  const summary = screen.getByRole("region", { name: "Period summary" });
  expect(within(summary).getByText("Returned").nextSibling).toHaveTextContent("8");
  expect(within(summary).getByText("Added").nextSibling).toHaveTextContent("4");

  expect(screen.getByRole("heading", { name: "Completed trend" })).toBeInTheDocument();

  const table = screen.getByRole("table");
  const headers = within(table).getAllByRole("columnheader").map((cell) => cell.textContent);
  expect(headers).toEqual([
    "From",
    "To",
    "Care added",
    "Care started",
    "Care completed",
    "Care cancelled",
    "Follow-ups opened",
    "Follow-ups contacted",
    "Follow-ups booked",
    "Follow-ups returned",
    "Follow-ups completed",
    "Follow-ups cancelled",
  ]);
  const first = within(table).getByRole("rowheader", { name: "2026-02-01" }).closest("tr");
  expect(first).not.toBeNull();
  const cells = within(first as HTMLElement).getAllByRole("cell").map((cell) => cell.textContent);
  expect(cells).toEqual(["2026-02-01", "4", "1", "3", "2", "5", "6", "7", "8", "9", "10"]);
  expect(within(table).getByRole("rowheader", { name: "2026-02-02" })).toBeInTheDocument();
  expect(
    screen.getByRole("region", { name: "Care and follow-up period table, scroll horizontally" }),
  ).toHaveAttribute("tabindex", "0");
});

test("a successful report with no steps shows zeros and clear empty copy", () => {
  render(
    <CareAnalyticsReport
      report={{
        ...report,
        open_care: { planned: 0, started: 0, patients: 0 },
        summary: { care: zeroCare, follow_ups: zeroFollowUps },
        buckets: [report.buckets[1]],
      }}
    />,
  );

  expect(screen.getByText("No care or follow-up steps were recorded in this range.")).toBeInTheDocument();
  expect(screen.getByText("Care items planned now").nextSibling).toHaveTextContent("0");
  expect(within(screen.getByRole("table")).getAllByRole("cell")).toHaveLength(11);
});
