import { calendarHref } from "@/features/calendar/links";
import type {
  InventoryBatch,
  InventoryItem,
  InventoryItemDetail,
  StockTransaction,
} from "@/lib/api/client";
import { formatDueOn } from "@/lib/dates";

export type InventoryRow = {
  id: string;
  name: string;
  categoryId: string;
  categoryName: string;
  unit: string;
  threshold: number;
  batchCount: number;
  stock: number;
  usableStock: number;
  alerts: InventoryItem["alerts"];
  status: InventoryItem["status"];
  statusLabel: string;
};

export type BatchRow = {
  id: string;
  batchNumber: string;
  expiryOn: string | null;
  expiryLabel: string;
  expired: boolean;
  expiringSoon: boolean;
  quantity: number;
};

export type HistoryEntry = {
  id: string;
  typeLabel: string;
  reasonLabel: string;
  changeLabel: string;
  batchNumber: string;
  recordedBy: string;
  whenLabel: string;
  visitHref: string | null;
};

export type HistoryView = {
  status: "ready" | "empty" | "error";
  rows: HistoryEntry[];
  total: number;
  page: number;
  pageSize: number;
};

export function inventoryRow(item: InventoryItem): InventoryRow {
  return {
    id: item.id,
    name: item.name,
    categoryId: item.category.id,
    categoryName: item.category.name,
    unit: item.unit,
    threshold: item.low_stock_threshold,
    batchCount: item.batch_count,
    stock: item.stock,
    usableStock: item.usable_stock,
    alerts: item.alerts,
    status: item.status,
    statusLabel: item.status === "active" ? "Active" : "Inactive",
  };
}

export function batchRow(batch: InventoryBatch): BatchRow {
  return {
    id: batch.id,
    batchNumber: batch.batch_number,
    expiryOn: batch.expiry_on,
    expiryLabel: batch.expiry_on === null ? "No expiry" : formatDueOn(batch.expiry_on),
    expired: batch.expired,
    expiringSoon: batch.expiring_soon,
    quantity: batch.quantity,
  };
}

const TYPE_LABELS = {
  restock: "Restock",
  adjustment: "Adjustment",
  consumption: "Used in visit",
} as const;
const REASON_LABELS = { damaged: "Damaged", expired: "Expired", correction: "Correction" } as const;

export function historyEntry(
  row: StockTransaction,
  options?: { linkConsumptionVisit?: boolean },
): HistoryEntry {
  const linkVisit = options?.linkConsumptionVisit ?? true;
  const change =
    row.quantity_change > 0 ? `+${row.quantity_change}` : String(row.quantity_change);
  return {
    id: row.id,
    typeLabel: TYPE_LABELS[row.type],
    reasonLabel: row.reason === null ? "—" : REASON_LABELS[row.reason],
    changeLabel: change,
    batchNumber: row.batch.batch_number,
    recordedBy: row.recorded_by,
    whenLabel: formatRecordedAt(row.created_at),
    visitHref:
      linkVisit && row.type === "consumption" && row.visit_on !== null
        ? calendarHref({ view: "day", date: row.visit_on, clinician: null })
        : null,
  };
}

export function formatRecordedAt(value: string): string {
  const match = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/.exec(value);
  if (match === null) return value;
  return `${formatDueOn(`${match[1]}-${match[2]}-${match[3]}`)}, ${match[4]}:${match[5]}`;
}

export function detailBatches(item: InventoryItemDetail): BatchRow[] {
  return item.batches.map((batch) => batchRow(batch));
}
