export type LabWorkStatus = "pending" | "ready" | "collected" | "cancelled";

/** One bad row refuses the whole list, so a screen never shows a partial one. */
export function listData<T>(value: unknown, parseItem: (item: unknown) => T | null): T[] | null {
  if (!Array.isArray(value)) return null;
  const rows: T[] = [];
  for (const item of value) {
    const row = parseItem(item);
    if (row === null) return null;
    rows.push(row);
  }
  return rows;
}

export function pageData<T>(
  value: unknown,
  parseItem: (item: unknown) => T | null,
): { items: T[]; page: number; page_size: number; total: number } | null {
  if (!isRecord(value)) return null;
  const items = listData(value.items, parseItem);
  const page = numberField(value, "page");
  const pageSize = numberField(value, "page_size");
  const total = numberField(value, "total");
  if (items === null || page === null || pageSize === null || total === null) return null;
  return { items, page, page_size: pageSize, total };
}

export function partyData(value: unknown): { id: string; full_name: string } | null {
  if (!isRecord(value)) return null;
  const id = stringField(value, "id");
  const fullName = stringField(value, "full_name");
  if (id === null || fullName === null) return null;
  return { id, full_name: fullName };
}

export function idNameData(value: unknown): { id: string; name: string } | null {
  if (!isRecord(value)) return null;
  const id = stringField(value, "id");
  const name = stringField(value, "name");
  if (id === null || name === null) return null;
  return { id, name };
}

export function isLabWorkStatus(value: unknown): value is LabWorkStatus {
  return value === "pending" || value === "ready" || value === "collected" || value === "cancelled";
}

export function patientContactData(
  value: unknown,
): { id: string; display_id: string; full_name: string; phone: string } | null {
  if (!isRecord(value)) return null;
  const id = stringField(value, "id");
  const displayId = stringField(value, "display_id");
  const fullName = stringField(value, "full_name");
  const phone = stringField(value, "phone");
  if (id === null || displayId === null || fullName === null || phone === null) return null;
  return { id, display_id: displayId, full_name: fullName, phone };
}

export function wholeNumber(value: string): number | string {
  if (!/^(0|[1-9]\d*)$/.test(value)) return value;
  const parsed = Number(value);
  if (!Number.isSafeInteger(parsed)) return value;
  return parsed;
}

export function signedNumber(value: string): number | string {
  if (!/^-?(0|[1-9]\d*)$/.test(value)) return value;
  const parsed = Number(value);
  if (!Number.isSafeInteger(parsed)) return value;
  return parsed;
}

export function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

export function stringField(value: Record<string, unknown>, key: string): string | null {
  const field = value[key];
  if (typeof field !== "string") return null;
  return field;
}

export function numberField(value: Record<string, unknown>, key: string): number | null {
  const field = value[key];
  if (typeof field !== "number" || !Number.isFinite(field)) return null;
  return field;
}

export function stringListField(value: Record<string, unknown>, key: string): string[] | null {
  const field = value[key];
  if (!Array.isArray(field) || !field.every((item) => typeof item === "string")) return null;
  return field;
}
