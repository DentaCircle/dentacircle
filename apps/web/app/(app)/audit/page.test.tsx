import { render, screen } from "@testing-library/react";
import { beforeEach, expect, test, vi } from "vitest";

import AuditPage from "@/app/(app)/audit/page";
import { requireUser } from "@/features/auth/current-user";
import { getClinicDay } from "@/lib/api/client";

vi.mock("@/features/auth/current-user", () => ({ requireUser: vi.fn() }));
vi.mock("@/features/patients/session", () => ({
  sessionCookieHeader: vi.fn().mockResolvedValue("dc_session=synthetic"),
}));
vi.mock("@/lib/api/client", () => ({ getClinicDay: vi.fn() }));
vi.mock("@/features/audit/audit-log", () => ({
  AuditLog: (props: { filters: object; timezone: string }) => (
    <p data-testid="audit-log">{JSON.stringify(props.filters)} {props.timezone}</p>
  ),
}));

const user = {
  id: "synthetic",
  email: "synthetic@x.test",
  full_name: "Synthetic User",
  roles: ["clinic_admin"],
  clinic: { id: "synthetic", name: "Synthetic Clinic" },
};

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(requireUser).mockResolvedValue(user);
  vi.mocked(getClinicDay).mockResolvedValue({ ok: true, data: { timezone: "Asia/Kolkata" } });
});

test.each(["clinician", "receptionist", "inventory_admin"])(
  "%s sees the no-access state, not a table",
  async (role) => {
    vi.mocked(requireUser).mockResolvedValue({ ...user, roles: [role] });
    render(await AuditPage({ searchParams: Promise.resolve({}) }));
    expect(screen.getByRole("alert")).toHaveTextContent("You do not have access.");
    expect(screen.queryByTestId("audit-log")).not.toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
    expect(getClinicDay).not.toHaveBeenCalled();
  },
);

test("clinic admin gets filters from the URL and the clinic timezone", async () => {
  render(await AuditPage({
    searchParams: Promise.resolve({ from: "2026-06-01", to: "2026-06-15", entity_type: "patient", action: "" }),
  }));
  expect(screen.getByTestId("audit-log")).toHaveTextContent(
    '{"from":"2026-06-01","to":"2026-06-15","entity_type":"patient"} Asia/Kolkata',
  );
  expect(screen.getByLabelText("Record type")).toHaveValue("patient");
  expect(screen.getByLabelText("Action")).toHaveValue("");
  expect(screen.getByLabelText("From")).toHaveValue("2026-06-01");
  expect(screen.getByRole("button", { name: "Apply" })).toBeInTheDocument();
});

test("missing clinic details are an error, not an empty log", async () => {
  vi.mocked(getClinicDay).mockResolvedValue({ ok: false, error: { kind: "network", message: "x" } } as never);
  render(await AuditPage({ searchParams: Promise.resolve({}) }));
  expect(screen.getByRole("alert")).toHaveTextContent("could not be loaded");
  expect(screen.queryByTestId("audit-log")).not.toBeInTheDocument();
});
