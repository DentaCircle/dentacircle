import { afterEach, expect, test, vi } from "vitest";

import { auditQuery, canReadAudit, cleanFilters, fetchAuditPage } from "@/features/audit/client";

const item = {
  id: "11111111-1111-4111-8111-111111111111",
  occurred_at: "2026-06-15T04:30:00Z",
  actor: { kind: "staff", name: "Synthetic Admin" },
  entity_type: "patient",
  entity_id: "22222222-2222-4222-8222-222222222222",
  action: "update",
  changed_fields: ["phone"],
};

afterEach(() => vi.unstubAllGlobals());

function stubFetch(status: number, body: unknown) {
  const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify(body), { status }));
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

test("only clinic_admin may read the audit log", () => {
  expect(canReadAudit(["clinic_admin"])).toBe(true);
  expect(canReadAudit(["clinician", "clinic_admin"])).toBe(true);
  for (const role of ["clinician", "receptionist", "inventory_admin"]) expect(canReadAudit([role])).toBe(false);
});

test("builds the query from known, non-empty filters and the cursor", () => {
  expect(auditQuery({}, null)).toBe("");
  expect(auditQuery({ from: "2026-06-01", to: "2026-06-15", entity_type: "patient", action: "update" }, "abc"))
    .toBe("from=2026-06-01&to=2026-06-15&entity_type=patient&action=update&cursor=abc");
  expect(cleanFilters({ from: "", to: "2026-06-15", action: ["a", "b"], other: "x" })).toEqual({ to: "2026-06-15" });
});

test("reads a page through the same-origin proxy", async () => {
  const fetchMock = stubFetch(200, { items: [item], next_cursor: "next" });
  const result = await fetchAuditPage({ entity_type: "patient" }, "abc");
  expect(fetchMock.mock.calls[0][0]).toBe("/api/audit-events?entity_type=patient&cursor=abc");
  expect(result).toEqual({ kind: "ok", page: { items: [item], next_cursor: "next" } });
});

test.each([
  [422, "invalid"],
  [403, "forbidden"],
  [401, "unavailable"],
  [500, "unavailable"],
])("maps status %i to %s", async (status, kind) => {
  stubFetch(status, { error: { code: "x", message: "x", request_id: "x" } });
  expect(await fetchAuditPage({}, null)).toEqual({ kind });
});

test("a malformed body or a network failure is unavailable", async () => {
  stubFetch(200, { items: [{ ...item, actor: { kind: "staff" } }], next_cursor: null });
  expect(await fetchAuditPage({}, null)).toEqual({ kind: "unavailable" });
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));
  expect(await fetchAuditPage({}, null)).toEqual({ kind: "unavailable" });
});
