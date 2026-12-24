import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";

import { AuditLog } from "@/features/audit/audit-log";
import { fetchAuditPage, type AuditItem } from "@/features/audit/client";

vi.mock("@/features/audit/client", () => ({ fetchAuditPage: vi.fn() }));

function row(n: number, overrides: Partial<AuditItem> = {}): AuditItem {
  return {
    id: `00000000-0000-4000-8000-${String(n).padStart(12, "0")}`,
    occurred_at: "2026-06-15T04:30:00Z",
    actor: { kind: "staff", name: "Synthetic Admin" },
    entity_type: "patient",
    entity_id: "abcdef12-3456-4789-8abc-def012345678",
    action: "update",
    changed_fields: ["full_name", "phone"],
    ...overrides,
  };
}

beforeEach(() => vi.clearAllMocks());

test("shows rows in clinic time with a shortened record ID", async () => {
  vi.mocked(fetchAuditPage).mockResolvedValue({
    kind: "ok",
    page: {
      items: [row(1), row(2, { actor: { kind: "whatsapp" }, entity_type: "appointment", action: "create", changed_fields: [] })],
      next_cursor: null,
    },
  });
  render(<AuditLog filters={{ entity_type: "patient" }} timezone="Asia/Kolkata" />);

  expect(screen.getByRole("status")).toHaveTextContent("Loading audit events");
  const table = await screen.findByRole("table");
  expect(fetchAuditPage).toHaveBeenCalledWith({ entity_type: "patient" }, null);
  expect(within(table).getByRole("columnheader", { name: "Time (Asia/Kolkata)" })).toBeInTheDocument();
  const [first, second] = within(table).getAllByRole("row").slice(1);
  expect(first).toHaveTextContent("15 Jun 2026");
  expect(first).toHaveTextContent("10:00");
  expect(first).toHaveTextContent("Synthetic Admin");
  expect(first).toHaveTextContent("Patient");
  expect(first).toHaveTextContent("Updated");
  expect(first).toHaveTextContent("full name, phone");
  const id = within(first).getByText("abcdef12");
  expect(id).toHaveAttribute("title", "abcdef12-3456-4789-8abc-def012345678");
  expect(second).toHaveTextContent("WhatsApp (patient message)");
  expect(second).toHaveTextContent("Appointment");
  expect(second).toHaveTextContent("Created");
  expect(screen.queryByRole("button", { name: "Load more" })).not.toBeInTheDocument();
});

test("shows the empty state", async () => {
  vi.mocked(fetchAuditPage).mockResolvedValue({ kind: "ok", page: { items: [], next_cursor: null } });
  render(<AuditLog filters={{}} timezone="Asia/Kolkata" />);
  expect(await screen.findByText("No audit events in this range")).toBeInTheDocument();
  expect(screen.queryByRole("table")).not.toBeInTheDocument();
});

test("shows the error state and retries", async () => {
  vi.mocked(fetchAuditPage)
    .mockResolvedValueOnce({ kind: "unavailable" })
    .mockResolvedValueOnce({ kind: "ok", page: { items: [row(1)], next_cursor: null } });
  render(<AuditLog filters={{}} timezone="Asia/Kolkata" />);
  expect(await screen.findByRole("alert")).toHaveTextContent("could not be loaded");
  expect(screen.queryByRole("table")).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Retry" }));
  expect(await screen.findByRole("table")).toBeInTheDocument();
});

test("invalid filters and refused access are not shown as an empty table", async () => {
  vi.mocked(fetchAuditPage).mockResolvedValue({ kind: "invalid" });
  const { unmount } = render(<AuditLog filters={{ from: "2026-06-15" }} timezone="Asia/Kolkata" />);
  expect(await screen.findByRole("alert")).toHaveTextContent("Choose both dates");
  unmount();
  vi.mocked(fetchAuditPage).mockResolvedValue({ kind: "forbidden" });
  render(<AuditLog filters={{}} timezone="Asia/Kolkata" />);
  expect(await screen.findByRole("alert")).toHaveTextContent("You do not have access.");
  expect(screen.queryByText("No audit events in this range")).not.toBeInTheDocument();
});

test("load more appends the next page and hides once there is no cursor", async () => {
  vi.mocked(fetchAuditPage)
    .mockResolvedValueOnce({ kind: "ok", page: { items: [row(1)], next_cursor: "cursor-1" } })
    .mockResolvedValueOnce({ kind: "ok", page: { items: [row(2)], next_cursor: null } });
  render(<AuditLog filters={{ action: "update" }} timezone="Asia/Kolkata" />);
  await userEvent.click(await screen.findByRole("button", { name: "Load more" }));
  await waitFor(() => expect(screen.getAllByRole("row")).toHaveLength(3));
  expect(fetchAuditPage).toHaveBeenLastCalledWith({ action: "update" }, "cursor-1");
  expect(screen.queryByRole("button", { name: "Load more" })).not.toBeInTheDocument();
});

test("a failed load more keeps the rows and says so", async () => {
  vi.mocked(fetchAuditPage)
    .mockResolvedValueOnce({ kind: "ok", page: { items: [row(1)], next_cursor: "cursor-1" } })
    .mockResolvedValueOnce({ kind: "unavailable" });
  render(<AuditLog filters={{}} timezone="Asia/Kolkata" />);
  await userEvent.click(await screen.findByRole("button", { name: "Load more" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("More audit events could not be loaded");
  expect(screen.getAllByRole("row")).toHaveLength(2);
  expect(screen.getByRole("button", { name: "Load more" })).toBeEnabled();
});

test("load more shows no access when the API refuses it", async () => {
  vi.mocked(fetchAuditPage)
    .mockResolvedValueOnce({ kind: "ok", page: { items: [row(1)], next_cursor: "cursor-1" } })
    .mockResolvedValueOnce({ kind: "forbidden" });
  render(<AuditLog filters={{}} timezone="Asia/Kolkata" />);
  await userEvent.click(await screen.findByRole("button", { name: "Load more" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("You do not have access.");
  expect(screen.queryByRole("table")).not.toBeInTheDocument();
});
