import { render, screen } from "@testing-library/react";
import { beforeEach, expect, test, vi } from "vitest";

import RulesPage from "@/app/(app)/inventory/rules/page";
import { listAppointmentTypes, listResourceRules } from "@/lib/api/client";

vi.mock("@/features/auth/current-user", () => ({
  requireUser: vi.fn(async () => ({ roles: ["clinician"] })),
}));
vi.mock("@/features/patients/session", () => ({ sessionCookieHeader: vi.fn(async () => "dc_session=x") }));
vi.mock("@/features/inventory/active-items", () => ({
  listActiveInventoryItemsForRules: vi.fn(async () => ({ ok: true, data: [] })),
}));
vi.mock("@/lib/api/client", () => ({ listAppointmentTypes: vi.fn(), listResourceRules: vi.fn() }));

const TYPES = [
  { id: "t1", name: "Cleaning" },
  { id: "t2", name: "Filling" },
];

function failure(status: number) {
  return { ok: false as const, error: { kind: "api" as const, status, code: "x", message: "", requestId: "" } };
}

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(listAppointmentTypes).mockResolvedValue({
    ok: true,
    data: TYPES,
  } as Awaited<ReturnType<typeof listAppointmentTypes>>);
});

test.each([
  { first: 403, second: 500, text: "You do not have access." },
  { first: 500, second: 403, text: "Visit type rules could not be loaded." },
])("the first failed visit type decides the screen: $first then $second", async ({ first, second, text }) => {
  vi.mocked(listResourceRules).mockImplementation(async (_cookie, typeId) =>
    failure(typeId === "t1" ? first : second),
  );

  render(await RulesPage({ searchParams: Promise.resolve({}) }));

  expect(screen.getByRole("alert")).toHaveTextContent(text);
});

test("each visit type shows its own rules, in the order of the list", async () => {
  vi.mocked(listResourceRules).mockImplementation(async (_cookie, typeId) => ({
    ok: true,
    data: [{ item_id: `i-${typeId}`, item_name: `Item for ${typeId}`, quantity: 1 }],
  }) as Awaited<ReturnType<typeof listResourceRules>>);

  render(await RulesPage({ searchParams: Promise.resolve({}) }));

  expect(screen.getAllByRole("heading", { level: 2 }).map((heading) => heading.textContent)).toEqual([
    "Cleaning",
    "Filling",
  ]);
  expect(screen.getAllByRole("cell").map((cell) => cell.textContent)).toEqual([
    "Item for t1",
    "1",
    "Item for t2",
    "1",
  ]);
});
