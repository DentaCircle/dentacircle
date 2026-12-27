import type { ApiResult } from "@/lib/api/errors";
import { isRecord, listData, stringField } from "@/lib/api/parse";
import { cookieHeaders, getJson, sendJson } from "@/lib/api/requests";

export type CareItemStatus = "planned" | "started" | "completed" | "cancelled";

export type CareStatusTarget = "started" | "completed" | "cancelled";

export type CareItem = {
  id: string;
  name: string;
  status: CareItemStatus;
  created_at: string;
};

export type CarePlan = {
  id: string;
  patient_id: string;
  title: string;
  created_at: string;
  is_open: boolean;
  items: CareItem[];
};

export function listCarePlans(cookieHeader: string, patientId: string): Promise<ApiResult<CarePlan[]>> {
  return getJson(
    `/patients/${encodeURIComponent(patientId)}/care-plans`,
    carePlanListData,
    cookieHeaders(cookieHeader),
  );
}

export function createCarePlan(patientId: string, title: string): Promise<ApiResult<null>> {
  return sendJson("POST", `/api/patients/${encodeURIComponent(patientId)}/care-plans`, { title });
}

export function addCareItem(planId: string, name: string): Promise<ApiResult<null>> {
  return sendJson("POST", `/api/care-plans/${encodeURIComponent(planId)}/items`, { name });
}

export function renameCareItem(itemId: string, name: string): Promise<ApiResult<null>> {
  return sendJson("PATCH", `/api/care-items/${encodeURIComponent(itemId)}`, { name });
}

export function changeCareItemStatus(itemId: string, status: CareStatusTarget): Promise<ApiResult<null>> {
  return sendJson("POST", `/api/care-items/${encodeURIComponent(itemId)}/status`, { status });
}

export type CareSessionResult = "started" | "completed";

export type CareSessionItem = {
  care_item_id: string;
  name: string;
  plan_title: string;
  status: CareSessionResult;
};

export type CareSession = {
  id: string;
  appointment_id: string;
  patient_id: string;
  recorded_by_name: string;
  created_at: string;
  items: CareSessionItem[];
};

export function getCareSession(
  cookieHeader: string,
  appointmentId: string,
): Promise<ApiResult<{ session: CareSession | null }>> {
  return getJson(
    `/appointments/${encodeURIComponent(appointmentId)}/care-session`,
    careSessionEnvelope,
    cookieHeaders(cookieHeader),
  );
}

export function recordCareSession(
  appointmentId: string,
  items: { care_item_id: string; status: CareSessionResult }[],
): Promise<ApiResult<null>> {
  return sendJson("POST", `/api/appointments/${encodeURIComponent(appointmentId)}/care-session`, {
    items,
  });
}

function careSessionEnvelope(value: unknown): { session: CareSession | null } | null {
  if (!isRecord(value) || !("session" in value)) return null;
  if (value.session === null) return { session: null };
  const session = careSessionData(value.session);
  if (session === null) return null;
  return { session };
}

function careSessionData(value: unknown): CareSession | null {
  if (!isRecord(value)) return null;
  const id = stringField(value, "id");
  const appointmentId = stringField(value, "appointment_id");
  const patientId = stringField(value, "patient_id");
  const recordedByName = stringField(value, "recorded_by_name");
  const createdAt = stringField(value, "created_at");
  if (!Array.isArray(value.items)) return null;
  if (
    id === null ||
    appointmentId === null ||
    patientId === null ||
    recordedByName === null ||
    createdAt === null
  ) {
    return null;
  }
  const items: CareSessionItem[] = [];
  for (const item of value.items) {
    const line = careSessionItemData(item);
    if (line === null) return null;
    items.push(line);
  }
  return {
    id,
    appointment_id: appointmentId,
    patient_id: patientId,
    recorded_by_name: recordedByName,
    created_at: createdAt,
    items,
  };
}

function careSessionItemData(value: unknown): CareSessionItem | null {
  if (!isRecord(value)) return null;
  const careItemId = stringField(value, "care_item_id");
  const name = stringField(value, "name");
  const planTitle = stringField(value, "plan_title");
  const status = stringField(value, "status");
  if (careItemId === null || name === null || planTitle === null) return null;
  if (status !== "started" && status !== "completed") return null;
  return { care_item_id: careItemId, name, plan_title: planTitle, status };
}

function carePlanListData(value: unknown): CarePlan[] | null {
  return listData(value, carePlanData);
}

function carePlanData(value: unknown): CarePlan | null {
  if (!isRecord(value) || !Array.isArray(value.items)) return null;
  const id = stringField(value, "id");
  const patientId = stringField(value, "patient_id");
  const title = stringField(value, "title");
  const createdAt = stringField(value, "created_at");
  if (id === null || patientId === null || title === null || createdAt === null) return null;
  if (typeof value.is_open !== "boolean") return null;
  const items: CareItem[] = [];
  for (const entry of value.items) {
    const item = careItemData(entry);
    if (item === null) return null;
    items.push(item);
  }
  return { id, patient_id: patientId, title, created_at: createdAt, is_open: value.is_open, items };
}

function careItemData(value: unknown): CareItem | null {
  if (!isRecord(value)) return null;
  const id = stringField(value, "id");
  const name = stringField(value, "name");
  const createdAt = stringField(value, "created_at");
  const status = value.status;
  if (id === null || name === null || createdAt === null) return null;
  if (status !== "planned" && status !== "started" && status !== "completed" && status !== "cancelled") {
    return null;
  }
  return { id, name, status, created_at: createdAt };
}
