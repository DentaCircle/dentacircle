import { render, screen } from "@testing-library/react";
import { beforeEach, expect, test, vi } from "vitest";

import PatientsPage from "@/app/(app)/patients/page";
import { requireUser } from "@/features/auth/current-user";
import { listPatients } from "@/lib/api/client";

vi.mock("@/features/auth/current-user", () => ({ requireUser: vi.fn() }));
vi.mock("@/features/patients/session", () => ({ sessionCookieHeader: vi.fn(async () => "dc_session=x") }));
vi.mock("@/lib/api/client", () => ({ listPatients: vi.fn() }));

function signInAs(role: string) {
  vi.mocked(requireUser).mockResolvedValue({ roles: [role] } as Awaited<ReturnType<typeof requireUser>>);
}

beforeEach(() => vi.clearAllMocks());

test("a role without patient access is refused before anything is fetched", async () => {
  signInAs("inventory_admin");
  render(await PatientsPage({ searchParams: Promise.resolve({}) }));
  expect(screen.getByRole("alert")).toHaveTextContent("You do not have access.");
  expect(listPatients).not.toHaveBeenCalled();
});

test("the care team loads the list", async () => {
  signInAs("receptionist");
  vi.mocked(listPatients).mockResolvedValue({
    ok: true,
    data: { items: [], total: 0, page: 1, page_size: 20 },
  } as Awaited<ReturnType<typeof listPatients>>);
  render(await PatientsPage({ searchParams: Promise.resolve({}) }));
  expect(listPatients).toHaveBeenCalledTimes(1);
  expect(screen.queryByText("You do not have access.")).not.toBeInTheDocument();
});
