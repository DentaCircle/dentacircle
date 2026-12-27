import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, test, vi } from "vitest";

import { InventoryItemScreen } from "@/features/inventory/item-screen";
import {
  alertFromQuery,
  inventoryHref,
  inventoryItemHref,
  statusFromQuery,
} from "@/features/inventory/links";
import { InventoryListScreen } from "@/features/inventory/list-screen";
import { inventoryFailure, isInventoryNotice } from "@/features/inventory/notices";
import {
  batchRow,
  formatRecordedAt,
  historyEntry,
  type BatchRow,
  type InventoryRow,
} from "@/features/inventory/rows";
import { adjustInventoryBatch, restockInventoryBatch, type StockTransaction } from "@/lib/api/client";
import { pageFromQuery } from "@/lib/page-from-query";

const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));

vi.mock("next/navigation", () => ({ useRouter: () => router }));
vi.mock("@/lib/api/client", () => ({
  createInventoryCategory: vi.fn(),
  renameInventoryCategory: vi.fn(),
  createInventoryItem: vi.fn(),
  updateInventoryItem: vi.fn(),
  setInventoryItemStatus: vi.fn(),
  createInventoryBatch: vi.fn(),
  updateInventoryBatch: vi.fn(),
  restockInventoryBatch: vi.fn(),
  adjustInventoryBatch: vi.fn(),
}));

const restock = vi.mocked(restockInventoryBatch);
const adjust = vi.mocked(adjustInventoryBatch);

const gloves: InventoryRow = {
  id: "item-1",
  name: "Gloves M",
  categoryId: "cat-1",
  categoryName: "Consumables",
  unit: "box",
  threshold: 5,
  batchCount: 1,
  stock: 3,
  usableStock: 3,
  alerts: ["low_stock", "expiring_soon"],
  status: "active",
  statusLabel: "Active",
};

const batch: BatchRow = {
  id: "batch-1",
  batchNumber: "LOT-1",
  expiryOn: "2026-11-01",
  expiryLabel: "1 Nov 2026",
  expired: false,
  expiringSoon: true,
  quantity: 3,
};

const categories = [{ id: "cat-1", name: "Consumables", itemCount: 1 }];

function itemPage(props: Partial<Parameters<typeof InventoryItemScreen>[0]> = {}) {
  return render(
    <InventoryItemScreen
      status="ready"
      item={gloves}
      batches={[batch]}
      categories={categories}
      notice={null}
      canWrite
      {...props}
    />,
  );
}

beforeEach(() => {
  restock.mockReset();
  adjust.mockReset();
  router.push.mockReset();
  router.refresh.mockReset();
});

describe("the inventory item page", () => {
  test("shows the item, its alert badges and its batch", () => {
    itemPage();
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Gloves M");
    expect(screen.getByText("Low stock")).toBeInTheDocument();
    expect(screen.getAllByText("Expiring soon").length).toBeGreaterThan(0);
    expect(screen.getAllByText(/LOT-1/).length).toBeGreaterThan(0);
    expect(screen.getByText("Total stock 3 · Usable stock 3")).toBeInTheDocument();
  });

  test("a failed load says so and shows no item or forms", () => {
    itemPage({ status: "error", item: null, batches: [] });
    expect(screen.getByRole("alert")).toHaveTextContent("Inventory could not be loaded.");
    expect(screen.queryByRole("button", { name: "Add stock" })).not.toBeInTheDocument();
  });

  test("a refused load says no access", () => {
    itemPage({ status: "forbidden", item: null, batches: [] });
    expect(screen.getByRole("alert")).toHaveTextContent("You do not have access.");
  });

  test("a saved notice is shown", () => {
    itemPage({ notice: "stock-added" });
    expect(screen.getByText("Stock added.")).toBeInTheDocument();
  });
});

describe("the inventory alerts", () => {
  test("each alert shows as a labelled badge on its row", () => {
    const empty: InventoryRow = {
      ...gloves,
      id: "item-2",
      name: "Bib",
      stock: 0,
      usableStock: 0,
      alerts: ["out_of_stock", "expired"],
    };
    render(
      <InventoryListScreen
        status="ready"
        rows={[gloves, empty]}
        categories={categories}
        total={2}
        page={1}
        pageSize={20}
        filter={{ status: "active", categoryId: "", query: "" }}
        notice={null}
        canWrite={false}
      />,
    );
    const table = screen.getByRole("table");
    const [, first, second] = within(table).getAllByRole("row");
    expect(first).toHaveTextContent("Low stock");
    expect(first).toHaveTextContent("Expiring soon");
    expect(second).toHaveTextContent("Out of stock");
    expect(second).toHaveTextContent("Expired");
    const alerts = screen.getByRole("navigation", { name: "Alerts" });
    expect(within(alerts).getByRole("link", { name: "All" })).toHaveAttribute("aria-current", "page");
  });

  test("an alert filter with no rows says nothing matches", () => {
    render(
      <InventoryListScreen
        status="empty"
        rows={[]}
        categories={categories}
        total={0}
        page={1}
        pageSize={20}
        filter={{ status: "active", categoryId: "", query: "", alert: "low_stock" }}
        notice={null}
        canWrite={false}
      />,
    );
    expect(screen.getByText("No inventory items match these filters.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Low stock" })).toHaveAttribute("aria-current", "page");
  });

  test("a failed list load hides the alert links", () => {
    render(
      <InventoryListScreen
        status="error"
        rows={[]}
        categories={[]}
        total={0}
        page={1}
        pageSize={20}
        filter={{ status: "active", categoryId: "", query: "" }}
        notice={null}
        canWrite={false}
      />,
    );
    expect(screen.getByRole("alert")).toHaveTextContent("Inventory could not be loaded.");
    expect(screen.queryByRole("navigation", { name: "Alerts" })).not.toBeInTheDocument();
  });
});

describe("a stock movement", () => {
  test("added stock is sent and returns to the item with the notice", async () => {
    const user = userEvent.setup();
    restock.mockResolvedValue({ ok: true, data: null });
    itemPage();
    await user.type(screen.getByLabelText("Quantity"), "10");
    await user.click(screen.getByRole("button", { name: "Add stock" }));
    expect(restock).toHaveBeenCalledWith("batch-1", "10");
    expect(router.push).toHaveBeenCalledWith("/inventory/item-1?notice=stock-added");
  });

  test("a damaged adjustment that adds stock shows the field message", async () => {
    const user = userEvent.setup();
    adjust.mockResolvedValue({
      ok: false,
      error: {
        kind: "api",
        status: 422,
        code: "validation_error",
        message: "body.quantity_change: must_be_negative",
        requestId: "r",
      },
    });
    itemPage();
    await user.type(screen.getByLabelText("Quantity change"), "4");
    await user.selectOptions(screen.getByLabelText("Reason"), "damaged");
    await user.click(screen.getByRole("button", { name: "Adjust" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Damaged and expired adjustments must remove stock.",
    );
    expect(router.push).not.toHaveBeenCalled();
  });

  test("a thrown stock request shows the network message", async () => {
    const user = userEvent.setup();
    restock.mockRejectedValue(new Error("offline"));
    itemPage();
    await user.type(screen.getByLabelText("Quantity"), "1");
    await user.click(screen.getByRole("button", { name: "Add stock" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "The change could not reach the server. Try again.",
    );
  });
});

describe("inventory helpers", () => {
  const api = (status: number, code: string, message = "secret") =>
    ({ kind: "api", status, code, message, requestId: "r" }) as const;

  test("inventoryFailure maps each error to fixed text", () => {
    expect(inventoryFailure({ kind: "timeout", message: "x" }).form).toBe(
      "The change took too long. Try again.",
    );
    expect(inventoryFailure(api(409, "duplicate_name")).form).toBe("That name is already in use.");
    expect(inventoryFailure(api(409, "duplicate_batch")).form).toBe(
      "That batch number is already in use.",
    );
    expect(inventoryFailure(api(409, "item_inactive")).form).toBe(
      "This item is inactive. New batches cannot be added.",
    );
    expect(inventoryFailure(api(409, "invalid_status")).form).toBe(
      "This item already has that status.",
    );
    expect(inventoryFailure(api(403, "forbidden")).form).toBe("You do not have access.");
    expect(inventoryFailure(api(500, "internal")).form).toBe("Something went wrong.");
  });

  test("a 422 maps known fields and falls back to Check the form", () => {
    expect(
      inventoryFailure(api(422, "validation_error", "body.name: missing; body.unit: string_too_long")),
    ).toEqual({ form: null, fields: { name: "Enter a name.", unit: "Use a shorter unit." } });
    expect(inventoryFailure(api(422, "validation_error", "query.x: odd"))).toEqual({
      form: "Check the form.",
      fields: {},
    });
  });

  test("history rows label the type, the reason, the sign and the visit link", () => {
    const row: StockTransaction = {
      id: "t-1",
      type: "consumption",
      reason: null,
      quantity_change: -2,
      batch: { id: "batch-1", batch_number: "LOT-1" },
      recorded_by: "Sample Stock",
      created_at: "2026-10-05T14:30:00+05:30",
      appointment_id: "visit-1",
      visit_on: "2026-10-05",
    };
    const entry = historyEntry(row);
    expect(entry.typeLabel).toBe("Used in visit");
    expect(entry.reasonLabel).toBe("—");
    expect(entry.changeLabel).toBe("-2");
    expect(entry.whenLabel).toBe("5 Oct 2026, 14:30");
    expect(entry.visitHref).not.toBeNull();
    expect(historyEntry(row, { linkConsumptionVisit: false }).visitHref).toBeNull();
    const added = historyEntry({ ...row, type: "restock", quantity_change: 5, visit_on: null });
    expect(added.changeLabel).toBe("+5");
    expect(added.visitHref).toBeNull();
    expect(historyEntry({ ...row, type: "adjustment", reason: "damaged" }).reasonLabel).toBe(
      "Damaged",
    );
    expect(formatRecordedAt("not a date")).toBe("not a date");
  });

  test("a batch with no expiry says so", () => {
    expect(
      batchRow({
        id: "b",
        batch_number: "LOT",
        expiry_on: null,
        expired: false,
        expiring_soon: false,
        quantity: 1,
      } as Parameters<typeof batchRow>[0]).expiryLabel,
    ).toBe("No expiry");
  });

  test("query parsing falls back to safe defaults", () => {
    expect(statusFromQuery("all")).toBe("all");
    expect(statusFromQuery("bogus")).toBe("active");
    expect(alertFromQuery("expired")).toBe("expired");
    expect(alertFromQuery("bogus")).toBe("");
    expect(pageFromQuery("0")).toBe(1);
    expect(isInventoryNotice("stock-adjusted")).toBe(true);
    expect(isInventoryNotice(undefined)).toBe(false);
    expect(inventoryItemHref("item-1")).toBe("/inventory/item-1");
    expect(inventoryHref({ status: "active", categoryId: "", query: "" })).toBe(
      "/inventory?status=active",
    );
  });
});
