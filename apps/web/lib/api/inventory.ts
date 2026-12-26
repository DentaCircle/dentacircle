import type { ApiResult } from "@/lib/api/errors";
import {
  idNameData,
  isRecord,
  listData,
  numberField,
  pageData,
  signedNumber,
  stringField,
  wholeNumber,
} from "@/lib/api/parse";
import { cookieHeaders, getJson, sendJson, sendRequest } from "@/lib/api/requests";

export type InventoryCategory = { id: string; name: string; item_count: number };

export type InventoryItemStatus = "active" | "inactive";

export type InventoryListStatus = "active" | "inactive" | "all";

export type InventoryAlert = "out_of_stock" | "low_stock" | "expired" | "expiring_soon";

export type InventoryAlertFilter = InventoryAlert | "attention" | "";

export type InventoryItem = {
  id: string;
  name: string;
  category: { id: string; name: string };
  unit: string;
  low_stock_threshold: number;
  status: InventoryItemStatus;
  batch_count: number;
  stock: number;
  usable_stock: number;
  alerts: InventoryAlert[];
};

export type InventoryBatch = {
  id: string;
  batch_number: string;
  expiry_on: string | null;
  expired: boolean;
  expiring_soon: boolean;
  quantity: number;
  created_at: string;
};

export type StockReason = "damaged" | "expired" | "correction";

export type StockTransaction = {
  id: string;
  type: "restock" | "adjustment" | "consumption";
  reason: StockReason | null;
  quantity_change: number;
  batch: { id: string; batch_number: string };
  recorded_by: string;
  created_at: string;
  appointment_id: string | null;
  visit_on: string | null;
};

export type ResourceRule = { item_id: string; item_name: string; quantity: number };

export type StockTransactionPage = {
  items: StockTransaction[];
  total: number;
  page: number;
  page_size: number;
};

export type InventoryItemDetail = InventoryItem & { batches: InventoryBatch[] };

export type InventoryItemPage = {
  items: InventoryItem[];
  total: number;
  page: number;
  page_size: number;
};

export function listInventoryCategories(
  cookieHeader: string,
): Promise<ApiResult<InventoryCategory[]>> {
  return getJson("/inventory/categories", inventoryCategoryListData, cookieHeaders(cookieHeader));
}

export function listInventoryItems(
  cookieHeader: string,
  status: InventoryListStatus,
  categoryId: string,
  query: string,
  page: number,
  pageSize = 20,
  alert: InventoryAlertFilter = "",
): Promise<ApiResult<InventoryItemPage>> {
  const params = new URLSearchParams({
    status,
    page: String(page),
    page_size: String(pageSize),
  });
  if (alert !== "") params.set("alert", alert);
  if (categoryId !== "") params.set("category_id", categoryId);
  if (query !== "") params.set("q", query);
  return getJson(
    `/inventory/items?${params.toString()}`,
    inventoryItemPageData,
    cookieHeaders(cookieHeader),
  );
}

export function getInventoryItem(
  cookieHeader: string,
  itemId: string,
): Promise<ApiResult<InventoryItemDetail>> {
  return getJson(
    `/inventory/items/${encodeURIComponent(itemId)}`,
    inventoryItemDetailData,
    cookieHeaders(cookieHeader),
  );
}

export function createInventoryCategory(name: string): Promise<ApiResult<null>> {
  return sendJson("POST", "/api/inventory/categories", { name });
}

export function renameInventoryCategory(categoryId: string, name: string): Promise<ApiResult<null>> {
  return sendJson("PATCH", `/api/inventory/categories/${encodeURIComponent(categoryId)}`, { name });
}

export function createInventoryItem(input: {
  name: string;
  categoryId: string;
  unit: string;
  lowStockThreshold: string;
}): Promise<ApiResult<null>> {
  const threshold = Number(input.lowStockThreshold);
  return sendJson("POST", "/api/inventory/items", {
    name: input.name,
    category_id: input.categoryId,
    unit: input.unit,
    low_stock_threshold: Number.isInteger(threshold) ? threshold : input.lowStockThreshold,
  });
}

export function updateInventoryItem(
  itemId: string,
  input: { name: string; categoryId: string; unit: string; lowStockThreshold: string },
): Promise<ApiResult<null>> {
  const threshold = Number(input.lowStockThreshold);
  return sendJson("PATCH", `/api/inventory/items/${encodeURIComponent(itemId)}`, {
    name: input.name,
    category_id: input.categoryId,
    unit: input.unit,
    low_stock_threshold: Number.isInteger(threshold) ? threshold : input.lowStockThreshold,
  });
}

export function setInventoryItemStatus(
  itemId: string,
  status: InventoryItemStatus,
): Promise<ApiResult<null>> {
  return sendJson("POST", `/api/inventory/items/${encodeURIComponent(itemId)}/status`, { status });
}

export function createInventoryBatch(
  itemId: string,
  batchNumber: string,
  expiryOn: string,
): Promise<ApiResult<null>> {
  const body: { batch_number: string; expiry_on?: string } = { batch_number: batchNumber };
  if (expiryOn !== "") body.expiry_on = expiryOn;
  return sendJson("POST", `/api/inventory/items/${encodeURIComponent(itemId)}/batches`, body);
}

export function listInventoryTransactions(
  cookieHeader: string,
  itemId: string,
  page: number,
): Promise<ApiResult<StockTransactionPage>> {
  const params = new URLSearchParams({ page: String(page), page_size: "20" });
  return getJson(
    `/inventory/items/${encodeURIComponent(itemId)}/transactions?${params.toString()}`,
    stockTransactionPageData,
    cookieHeaders(cookieHeader),
  );
}

export function listResourceRules(
  cookieHeader: string,
  typeId: string,
): Promise<ApiResult<ResourceRule[]>> {
  return getJson(
    `/appointment-types/${encodeURIComponent(typeId)}/resource-rules`,
    resourceRuleListData,
    cookieHeaders(cookieHeader),
  );
}

export function saveResourceRule(
  typeId: string,
  itemId: string,
  quantity: string,
): Promise<ApiResult<null>> {
  return sendJson(
    "PUT",
    `/api/appointment-types/${encodeURIComponent(typeId)}/resource-rules/${encodeURIComponent(itemId)}`,
    { quantity: wholeNumber(quantity) },
  );
}

export function removeResourceRule(typeId: string, itemId: string): Promise<ApiResult<null>> {
  return sendRequest(
    `/api/appointment-types/${encodeURIComponent(typeId)}/resource-rules/${encodeURIComponent(itemId)}`,
    { method: "DELETE" },
  );
}

export function restockInventoryBatch(batchId: string, quantity: string): Promise<ApiResult<null>> {
  return sendJson("POST", `/api/inventory/batches/${encodeURIComponent(batchId)}/restock`, {
    quantity: wholeNumber(quantity),
  });
}

export function adjustInventoryBatch(
  batchId: string,
  quantityChange: string,
  reason: string,
): Promise<ApiResult<null>> {
  return sendJson("POST", `/api/inventory/batches/${encodeURIComponent(batchId)}/adjustments`, {
    quantity_change: signedNumber(quantityChange),
    reason,
  });
}

export function updateInventoryBatch(
  batchId: string,
  batchNumber: string,
  expiryOn: string,
): Promise<ApiResult<null>> {
  return sendJson("PATCH", `/api/inventory/batches/${encodeURIComponent(batchId)}`, {
    batch_number: batchNumber,
    expiry_on: expiryOn === "" ? null : expiryOn,
  });
}

function inventoryCategoryListData(value: unknown): InventoryCategory[] | null {
  return listData(value, inventoryCategoryData);
}

function inventoryCategoryData(value: unknown): InventoryCategory | null {
  if (!isRecord(value)) return null;
  const id = stringField(value, "id");
  const name = stringField(value, "name");
  const itemCount = numberField(value, "item_count");
  if (id === null || name === null || itemCount === null) return null;
  return { id, name, item_count: itemCount };
}

function inventoryItemPageData(value: unknown): InventoryItemPage | null {
  return pageData(value, inventoryItemData);
}

function inventoryItemDetailData(value: unknown): InventoryItemDetail | null {
  const item = inventoryItemData(value);
  if (item === null || !isRecord(value) || !Array.isArray(value.batches)) return null;
  const batches: InventoryBatch[] = [];
  for (const batch of value.batches) {
    const row = inventoryBatchData(batch);
    if (row === null) return null;
    batches.push(row);
  }
  return { ...item, batches };
}

function inventoryItemData(value: unknown): InventoryItem | null {
  if (!isRecord(value)) return null;
  const id = stringField(value, "id");
  const name = stringField(value, "name");
  const unit = stringField(value, "unit");
  const threshold = numberField(value, "low_stock_threshold");
  const batchCount = numberField(value, "batch_count");
  const stock = numberField(value, "stock");
  const usable = numberField(value, "usable_stock");
  const alerts = value.alerts;
  if (!Array.isArray(alerts) || !alerts.every((a) => a === "out_of_stock" || a === "low_stock" || a === "expired" || a === "expiring_soon")) return null;
  const status = value.status;
  const category = idNameData(value.category);
  if (
    id === null ||
    name === null ||
    unit === null ||
    threshold === null ||
    batchCount === null ||
    stock === null || usable === null
  ) {
    return null;
  }
  if (category === null || (status !== "active" && status !== "inactive")) return null;
  return {
    id,
    name,
    category,
    unit,
    low_stock_threshold: threshold,
    status,
    batch_count: batchCount,
    stock,
    usable_stock: usable,
    alerts,
  };
}

function inventoryBatchData(value: unknown): InventoryBatch | null {
  if (!isRecord(value)) return null;
  const id = stringField(value, "id");
  const batchNumber = stringField(value, "batch_number");
  const createdAt = stringField(value, "created_at");
  const expiry = value.expiry_on;
  if (id === null || batchNumber === null || createdAt === null) return null;
  if (expiry !== null && typeof expiry !== "string") return null;
  const quantity = numberField(value, "quantity");
  if (typeof value.expired !== "boolean" || typeof value.expiring_soon !== "boolean" || quantity === null) return null;
  return {
    id,
    batch_number: batchNumber,
    expiry_on: expiry,
    expired: value.expired,
    expiring_soon: value.expiring_soon,
    quantity,
    created_at: createdAt,
  };
}

function stockTransactionPageData(value: unknown): StockTransactionPage | null {
  return pageData(value, stockTransactionData);
}

function stockTransactionData(value: unknown): StockTransaction | null {
  if (!isRecord(value)) return null;
  const id = stringField(value, "id");
  const recordedBy = stringField(value, "recorded_by");
  const createdAt = stringField(value, "created_at");
  const quantityChange = numberField(value, "quantity_change");
  const batch = stockBatchLinkData(value.batch);
  const type = value.type;
  const reason = value.reason;
  if (id === null || recordedBy === null || createdAt === null || quantityChange === null) return null;
  if (
    batch === null ||
    (type !== "restock" && type !== "adjustment" && type !== "consumption")
  ) {
    return null;
  }
  if (reason !== null && reason !== "damaged" && reason !== "expired" && reason !== "correction") {
    return null;
  }
  const appointmentId = value.appointment_id;
  const visitOn = value.visit_on;
  if (appointmentId !== null && typeof appointmentId !== "string") return null;
  if (visitOn !== null && typeof visitOn !== "string") return null;
  return {
    id,
    type,
    reason,
    quantity_change: quantityChange,
    batch,
    recorded_by: recordedBy,
    created_at: createdAt,
    appointment_id: appointmentId,
    visit_on: visitOn,
  };
}

function resourceRuleListData(value: unknown): ResourceRule[] | null {
  return listData(value, resourceRuleData);
}

function resourceRuleData(value: unknown): ResourceRule | null {
  if (!isRecord(value)) return null;
  const itemId = stringField(value, "item_id");
  const itemName = stringField(value, "item_name");
  const quantity = numberField(value, "quantity");
  if (itemId === null || itemName === null || quantity === null) return null;
  return { item_id: itemId, item_name: itemName, quantity };
}

function stockBatchLinkData(value: unknown): { id: string; batch_number: string } | null {
  if (!isRecord(value)) return null;
  const id = stringField(value, "id");
  const batchNumber = stringField(value, "batch_number");
  if (id === null || batchNumber === null) return null;
  return { id, batch_number: batchNumber };
}
