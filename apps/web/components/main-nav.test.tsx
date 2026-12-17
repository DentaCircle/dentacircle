import { render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { MainNav } from "@/components/main-nav";

const path = vi.hoisted(() => ({ value: "/patients/new" }));

vi.mock("next/navigation", () => ({
  usePathname: () => path.value,
}));

afterEach(() => {
  path.value = "/patients/new";
});

test("patients stays current on the new-patient page", () => {
  render(<MainNav roles={["clinic_admin"]} />);

  expect(screen.getByRole("link", { name: "Patients" })).toHaveAttribute("aria-current", "page");
  expect(screen.getByRole("link", { name: "Dashboard" })).not.toHaveAttribute("aria-current");
});

test("calendar is current on the calendar page", () => {
  path.value = "/calendar";
  render(<MainNav roles={["clinic_admin"]} />);

  expect(screen.getByRole("link", { name: "Calendar" })).toHaveAttribute("href", "/calendar");
  expect(screen.getByRole("link", { name: "Calendar" })).toHaveAttribute("aria-current", "page");
});

test("follow-ups stays current on the book page", () => {
  path.value = "/follow-ups/fu-1/book";
  render(<MainNav roles={["clinic_admin"]} />);

  expect(screen.getByRole("link", { name: "Follow-ups" })).toHaveAttribute("href", "/follow-ups");
  expect(screen.getByRole("link", { name: "Follow-ups" })).toHaveAttribute("aria-current", "page");
  expect(screen.getByRole("link", { name: "Calendar" })).not.toHaveAttribute("aria-current");
});

test("recalls stays current on the book page", () => {
  path.value = "/recalls/rc-1/book";
  render(<MainNav roles={["clinic_admin"]} />);

  expect(screen.getByRole("link", { name: "Recalls" })).toHaveAttribute("href", "/recalls");
  expect(screen.getByRole("link", { name: "Recalls" })).toHaveAttribute("aria-current", "page");
  expect(screen.getByRole("link", { name: "Follow-ups" })).not.toHaveAttribute("aria-current");
});

test("inventory stays current on an item page", () => {
  path.value = "/inventory/item-1";
  render(<MainNav roles={["clinic_admin"]} />);

  expect(screen.getByRole("link", { name: "Inventory" })).toHaveAttribute("href", "/inventory");
  expect(screen.getByRole("link", { name: "Inventory" })).toHaveAttribute("aria-current", "page");
});

test("patients stays current on the detail and edit pages", () => {
  path.value = "/patients/00000000-0000-4000-8000-000000000010";
  const { rerender } = render(<MainNav roles={["clinic_admin"]} />);
  expect(screen.getByRole("link", { name: "Patients" })).toHaveAttribute("aria-current", "page");

  path.value = "/patients/00000000-0000-4000-8000-000000000010/edit";
  rerender(<MainNav roles={["clinic_admin"]} />);
  expect(screen.getByRole("link", { name: "Patients" })).toHaveAttribute("aria-current", "page");
});

test("the sidebar shows only the entries the roles can open", () => {
  render(<MainNav roles={["receptionist"]} />);

  expect(screen.queryByRole("link", { name: "Inventory" })).not.toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Messages" })).toHaveAttribute("href", "/messages");
});

test("the audit log entry links to /audit for clinic_admin and is current there", () => {
  path.value = "/audit";
  render(<MainNav roles={["clinic_admin"]} />);

  const link = screen.getByRole("link", { name: "Audit log" });
  expect(link).toHaveAttribute("href", "/audit");
  expect(link).toHaveAttribute("aria-current", "page");
});

test("a clinician does not see the audit log entry", () => {
  render(<MainNav roles={["clinician"]} />);

  expect(screen.queryByRole("link", { name: "Audit log" })).toBeNull();
});
