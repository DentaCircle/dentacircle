import { render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import ConversationPage from "@/app/(app)/patients/[id]/messages/page";

const mocks = vi.hoisted(() => ({ user: vi.fn(), day: vi.fn() }));
vi.mock("@/features/auth/current-user", () => ({ requireUser: mocks.user }));
vi.mock("@/features/patients/session", () => ({ sessionCookieHeader: async () => "dc_session=synthetic" }));
vi.mock("@/lib/api/client", () => ({ getClinicDay: mocks.day }));
vi.mock("@/features/messages/conversation", () => ({
  Conversation: ({ patientId }: { patientId: string }) => <p>Conversation with {patientId}</p>,
}));

const fetchMock = vi.fn();
const props = { params: Promise.resolve({ id: "p1" }) };

beforeEach(() => {
  vi.clearAllMocks();
  vi.stubGlobal("fetch", fetchMock);
  mocks.day.mockResolvedValue({ ok: true, data: { timezone: "Asia/Kolkata" } });
});
afterEach(() => vi.unstubAllGlobals());

test("a role without messaging access sees the access screen and nothing is loaded", async () => {
  mocks.user.mockResolvedValue({ roles: ["inventory_admin"], clinic: { name: "Synthetic Clinic" } });
  render(await ConversationPage(props));
  expect(screen.getByRole("alert")).toHaveTextContent("You do not have access.");
  expect(screen.queryByText(/Conversation with/)).not.toBeInTheDocument();
  expect(mocks.day).not.toHaveBeenCalled();
  expect(fetchMock).not.toHaveBeenCalled();
});

test.each(["clinic_admin", "clinician", "receptionist"])("%s sees the conversation", async (role) => {
  mocks.user.mockResolvedValue({ roles: [role], clinic: { name: "Synthetic Clinic" } });
  render(await ConversationPage(props));
  expect(screen.getByText("Conversation with p1")).toBeInTheDocument();
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
});
