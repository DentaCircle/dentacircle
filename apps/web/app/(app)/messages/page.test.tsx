import { render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import MessagesPage from "@/app/(app)/messages/page";

const mocks = vi.hoisted(() => ({ user: vi.fn(), day: vi.fn() }));
vi.mock("@/features/auth/current-user", () => ({ requireUser: mocks.user }));
vi.mock("@/features/patients/session", () => ({ sessionCookieHeader: async () => "dc_session=synthetic" }));
vi.mock("@/lib/api/client", () => ({ getClinicDay: mocks.day }));
vi.mock("@/features/messages/inbox", () => ({
  Inbox: ({ timezone }: { timezone: string }) => <p>Inbox in {timezone}</p>,
}));

const fetchMock = vi.fn();

beforeEach(() => {
  vi.clearAllMocks();
  vi.stubGlobal("fetch", fetchMock);
  mocks.day.mockResolvedValue({ ok: true, data: { timezone: "Asia/Kolkata" } });
});
afterEach(() => vi.unstubAllGlobals());

test("a role without messaging access sees the access screen and nothing is loaded", async () => {
  mocks.user.mockResolvedValue({ roles: ["inventory_admin"] });
  render(await MessagesPage());
  expect(screen.getByRole("alert")).toHaveTextContent("You do not have access.");
  expect(screen.queryByText(/Inbox/)).not.toBeInTheDocument();
  expect(mocks.day).not.toHaveBeenCalled();
  expect(fetchMock).not.toHaveBeenCalled();
});

test.each(["clinic_admin", "clinician", "receptionist"])("%s sees the inbox", async (role) => {
  mocks.user.mockResolvedValue({ roles: [role] });
  render(await MessagesPage());
  expect(screen.getByText("Inbox in Asia/Kolkata")).toBeInTheDocument();
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
});
