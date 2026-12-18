import { render, screen, within } from "@testing-library/react";
import { expect, test } from "vitest";
import { DashboardScreen } from "@/features/dashboard/dashboard-screen";
import type { DashboardData } from "@/features/dashboard/load-dashboard";
import type { CalendarVisit, CurrentUser } from "@/lib/api/client";

const user: CurrentUser = { id: "synthetic-user", full_name: "Synthetic User", email: "synthetic@x.test", roles: ["receptionist"], clinic: { id: "synthetic-clinic", name: "Synthetic Clinic" } };
const page = { items: [], total: 0, page: 1, page_size: 20 };
const blank: DashboardData = { mode: "coordination", today: "2026-10-26", timezone: "Asia/Kolkata", appointments: [], followUps: page, recalls: page, lab: page, reminders: page, inventory: null };
const visit: CalendarVisit = { id: "synthetic-visit", starts_at: "2026-10-26T09:30:00+05:30", ends_at: "2026-10-26T10:00:00+05:30", status: "completed", patient: { id: "synthetic-patient", full_name: "Synthetic Patient", display_id: "P-0001" }, clinician: { id: "synthetic-clinician", full_name: "Synthetic Clinician" }, appointment_type: { id: "synthetic-type", name: "Scaling" } };

test("empty dashboard has honest zero totals, clinic date and existing shortcuts", () => {
  render(<DashboardScreen user={user} data={blank} />);
  expect(screen.getByText("Monday, 26 October")).toBeInTheDocument();
  expect(screen.getByText("No appointments today")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Appointments today: 0" })).toHaveAttribute("href", "/calendar?date=2026-10-26");
  expect(screen.getByRole("link", { name: "Register patient" })).toHaveAttribute("href", "/patients/new");
  expect(screen.getByRole("link", { name: "Find patient" })).toHaveAttribute("href", "/patients");
  expect(screen.queryByRole("progressbar")).not.toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Reminders due: 0" })).toHaveAttribute("href", "/reminders?view=due&page=1");
});

test("shows total counts, sorted six-visit preview, clinic wall time and patient links", () => {
  const visits = Array.from({ length: 8 }, (_, i) => ({ ...visit, id: `visit-${i}`, starts_at: `2026-10-26T${String(16-i).padStart(2, "0")}:30:00+05:30` }));
  render(<DashboardScreen user={user} data={{ ...blank, appointments: visits, followUps: { ...page, total: 42 }, recalls: { ...page, total: 31 }, lab: { ...page, total: 27 } }} />);
  expect(screen.getByRole("link", { name: "Appointments today: 8" })).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Follow-ups due: 42" })).toHaveAttribute("href", "/follow-ups?view=due&page=1");
  expect(screen.getByRole("link", { name: "Recalls due: 31" })).toHaveAttribute("href", "/recalls?view=due&page=1");
  expect(screen.getByRole("link", { name: "Open lab work: 27" })).toHaveAttribute("href", "/lab?view=open&page=1");
  const agenda = screen.getByRole("region", { name: "Today's appointments" });
  expect(within(agenda).getAllByRole("listitem")).toHaveLength(6);
  expect(within(agenda).getAllByRole("listitem")[0]).toHaveTextContent("09:30");
  expect(within(agenda).getAllByRole("link", { name: "Synthetic Patient" })[0]).toHaveAttribute("href", "/patients/synthetic-patient");
  expect(screen.getByText("Showing 6 of 8 appointments")).toBeInTheDocument();
  expect(screen.queryByRole("progressbar")).not.toBeInTheDocument();
});

test("unavailable data is not shown as zero, caught-up, or a fabricated date", () => {
  render(<DashboardScreen user={user} data={{ ...blank, today: null, timezone: null, appointments: null, followUps: null, recalls: null, lab: null, reminders: null }} />);
  expect(screen.getByRole("link", { name: "Follow-ups due: unavailable" })).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Appointments today: unavailable" })).toHaveAttribute("href", "/calendar");
  expect(screen.getByText("Clinic date unavailable")).toBeInTheDocument();
  expect(screen.queryByText("You’re all caught up")).not.toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Reminders due: unavailable" })).toBeInTheDocument();
});

test("follow-up preview links patients and distinguishes overdue from contacted", () => {
  const items = [{ id: "synthetic-followup", status: "contacted" as const, due_on: "2026-10-24", timing: "overdue" as const, patient: { id: "synthetic-patient", display_id: "P-0001", full_name: "Synthetic Patient", phone: "0000000000" } }];
  render(<DashboardScreen user={user} data={{ ...blank, followUps: { ...page, items, total: 1 } }} />);
  expect(screen.getByText("Overdue")).toBeInTheDocument();
  expect(screen.getByText("Contacted · ready to book")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Synthetic Patient" })).toHaveAttribute("href", "/patients/synthetic-patient");
});

test("inventory-only overview offers stock and rule destinations without patient shortcuts", () => {
  render(<DashboardScreen user={{ ...user, roles: ["inventory_admin"] }} data={{ ...blank, mode: "inventory" }} />);
  expect(screen.getByRole("link", { name: /Clinic inventory/ })).toHaveAttribute("href", "/inventory");
  expect(screen.getByRole("link", { name: /Visit type rules/ })).toHaveAttribute("href", "/inventory/rules");
  expect(screen.queryByRole("link", { name: "Register patient" })).not.toBeInTheDocument();
  expect(screen.queryByRole("region", { name: "Today's appointments" })).not.toBeInTheDocument();
});

test("puts today's appointments and attention before summary metrics", () => {
  render(<DashboardScreen user={user} data={blank} />);
  const agenda = screen.getByRole("region", { name: "Today's appointments" });
  const attention = screen.getByRole("region", { name: "Attention queue" });
  const metric = screen.getByRole("link", { name: "Appointments today: 0" });
  expect(agenda.compareDocumentPosition(metric) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  expect(attention.compareDocumentPosition(metric) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  expect(screen.getByRole("link", { name: "Open today’s calendar" })).toHaveAttribute("href", "/calendar?date=2026-10-26");
  expect(screen.queryByText("A clear view.")).not.toBeInTheDocument();
});

test("agenda breaks equal start times by visit ID", () => {
  const visits = [{ ...visit, id: "b", patient: { ...visit.patient, full_name: "Second Patient" } }, { ...visit, id: "a", patient: { ...visit.patient, full_name: "First Patient" } }];
  render(<DashboardScreen user={user} data={{ ...blank, appointments: visits }} />);
  const agenda = screen.getByRole("region", { name: "Today's appointments" });
  expect(within(agenda).getAllByRole("listitem")[0]).toHaveTextContent("First Patient");
});


test("inventory counts link to their filtered lists and may overlap", () => {
  render(<DashboardScreen user={{ ...user, roles: ["clinician"] }} data={{ ...blank, inventory: { out_of_stock: 3, low_stock: 0, expiring_soon: 3, expired: 1 } }} />);
  for (const [label, value, code] of [["Out of stock", 3, "out_of_stock"], ["Low stock", 0, "low_stock"], ["Expiring soon", 3, "expiring_soon"], ["Expired", 1, "expired"]]) {
    expect(screen.getByRole("link", { name: `${label}: ${value}` })).toHaveAttribute("href", `/inventory?status=active&alert=${code}&page=1`);
  }
  expect(screen.getByText(/appear in more than one category/)).toBeInTheDocument();
});

test("all clear requires four successful zero counts", () => {
  const inventory = { out_of_stock: 0, low_stock: 0, expiring_soon: 0, expired: 0 };
  const { rerender } = render(<DashboardScreen user={user} data={{ ...blank, inventory }} />);
  expect(screen.getByText("No inventory items need attention.")).toBeInTheDocument();
  rerender(<DashboardScreen user={user} data={{ ...blank, inventory: { ...inventory, expired: null } }} />);
  expect(screen.queryByText("No inventory items need attention.")).not.toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Expired: unavailable" })).toHaveTextContent("Unavailable");
});

test("analytics links appear for coordination roles only", () => {
  const { unmount } = render(<DashboardScreen user={user} data={blank} />);
  expect(screen.getByRole("link", { name: "Appointment analytics" })).toHaveAttribute("href", "/analytics");
  expect(screen.getByRole("link", { name: "Care and follow-up analytics" })).toHaveAttribute("href", "/analytics/care-follow-ups");
  unmount();
  render(<DashboardScreen user={{ ...user, roles: ["inventory_admin"] }} data={{ ...blank, mode: "inventory" }} />);
  expect(screen.queryByRole("link", { name: /analytics/i })).not.toBeInTheDocument();
});

test("shows the Audit log link to clinic_admin users only", () => {
  const { unmount } = render(<DashboardScreen user={{ ...user, roles: ["clinic_admin"] }} data={blank} />);
  expect(screen.getByRole("link", { name: "Audit log" })).toHaveAttribute("href", "/audit");
  unmount();
  for (const role of ["clinician", "receptionist", "inventory_admin"]) {
    const view = render(<DashboardScreen user={{ ...user, roles: [role] }} data={blank} />);
    expect(screen.queryByRole("link", { name: "Audit log" })).not.toBeInTheDocument();
    view.unmount();
  }
});
