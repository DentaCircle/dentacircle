import type { ApiResult } from "@/lib/api/errors";
import { idNameData, isRecord, pageData, patientContactData, stringField } from "@/lib/api/parse";
import { cookieHeaders, getJson, sendEmpty } from "@/lib/api/requests";

export type RecallStatus = "scheduled" | "contacted" | "booked";

export type RecallTiming = "overdue" | "due_today" | "upcoming";

export type RecallQueueView = "due" | "all";

export type RecallQueueItem = {
  id: string;
  status: RecallStatus;
  due_on: string;
  timing: RecallTiming;
  last_visit_on: string;
  recall_type: { id: string; name: string };
  patient: { id: string; display_id: string; full_name: string; phone: string };
};

export type RecallQueuePage = {
  items: RecallQueueItem[];
  total: number;
  page: number;
  page_size: number;
};

export function cancelRecall(recallId: string): Promise<ApiResult<null>> {
  return sendEmpty("POST", `/api/recalls/${encodeURIComponent(recallId)}/cancel`);
}

export function getRecall(
  cookieHeader: string,
  recallId: string,
): Promise<ApiResult<RecallQueueItem>> {
  return getJson(
    `/recalls/${encodeURIComponent(recallId)}`,
    recallQueueItemData,
    cookieHeaders(cookieHeader),
  );
}

export function listRecalls(
  cookieHeader: string,
  page: number,
  view: RecallQueueView = "due",
  pageSize = 20,
): Promise<ApiResult<RecallQueuePage>> {
  const params = new URLSearchParams({
    page: String(page),
    page_size: String(pageSize),
    view,
  });
  return getJson(`/recalls?${params.toString()}`, recallQueuePageData, cookieHeaders(cookieHeader));
}

function recallQueuePageData(value: unknown): RecallQueuePage | null {
  return pageData(value, recallQueueItemData);
}

function recallQueueItemData(value: unknown): RecallQueueItem | null {
  if (!isRecord(value)) return null;
  const id = stringField(value, "id");
  const dueOn = stringField(value, "due_on");
  const lastVisitOn = stringField(value, "last_visit_on");
  const status = value.status;
  const timing = value.timing;
  const recallType = idNameData(value.recall_type);
  const patient = patientContactData(value.patient);
  if (id === null || dueOn === null || lastVisitOn === null || recallType === null || patient === null) {
    return null;
  }
  if (status !== "scheduled" && status !== "contacted" && status !== "booked") return null;
  if (timing !== "overdue" && timing !== "due_today" && timing !== "upcoming") return null;
  return {
    id,
    status,
    due_on: dueOn,
    timing,
    last_visit_on: lastVisitOn,
    recall_type: recallType,
    patient,
  };
}
