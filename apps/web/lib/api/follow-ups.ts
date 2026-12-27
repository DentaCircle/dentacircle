import type { ApiResult } from "@/lib/api/errors";
import { isRecord, pageData, patientContactData, stringField } from "@/lib/api/parse";
import { cookieHeaders, getJson, sendEmpty, sendJson } from "@/lib/api/requests";

export type FollowUpStatus = "scheduled" | "contacted" | "booked";

export type FollowUpTiming = "overdue" | "due_today" | "upcoming";

export type FollowUpQueueView = "due" | "all";

export type FollowUp = {
  id: string;
  patient_id: string;
  appointment_id: string | null;
  status: FollowUpStatus;
  due_on: string;
  created_at: string;
};

export type FollowUpQueueItem = {
  id: string;
  status: FollowUpStatus;
  due_on: string;
  timing: FollowUpTiming;
  patient: { id: string; display_id: string; full_name: string; phone: string };
};

export type FollowUpQueuePage = {
  items: FollowUpQueueItem[];
  total: number;
  page: number;
  page_size: number;
};

export function cancelFollowUp(followUpId: string): Promise<ApiResult<null>> {
  return sendEmpty("POST", `/api/follow-ups/${encodeURIComponent(followUpId)}/cancel`);
}

export function createFollowUp(patientId: string, dueOn: string): Promise<ApiResult<null>> {
  return sendJson("POST", `/api/patients/${encodeURIComponent(patientId)}/follow-up`, { due_on: dueOn });
}

export function getFollowUp(
  cookieHeader: string,
  patientId: string,
): Promise<ApiResult<{ follow_up: FollowUp | null }>> {
  return getJson(
    `/patients/${encodeURIComponent(patientId)}/follow-up`,
    followUpEnvelope,
    cookieHeaders(cookieHeader),
  );
}

export function listFollowUps(
  cookieHeader: string,
  page: number,
  view: FollowUpQueueView = "due",
  pageSize = 20,
): Promise<ApiResult<FollowUpQueuePage>> {
  const params = new URLSearchParams({
    page: String(page),
    page_size: String(pageSize),
    view,
  });
  return getJson(`/follow-ups?${params.toString()}`, followUpQueuePageData, cookieHeaders(cookieHeader));
}

function followUpEnvelope(value: unknown): { follow_up: FollowUp | null } | null {
  if (!isRecord(value) || !("follow_up" in value)) return null;
  if (value.follow_up === null) return { follow_up: null };
  const followUp = followUpData(value.follow_up);
  if (followUp === null) return null;
  return { follow_up: followUp };
}

function followUpQueuePageData(value: unknown): FollowUpQueuePage | null {
  return pageData(value, followUpQueueItemData);
}

function followUpQueueItemData(value: unknown): FollowUpQueueItem | null {
  if (!isRecord(value)) return null;
  const id = stringField(value, "id");
  const dueOn = stringField(value, "due_on");
  const status = value.status;
  const timing = value.timing;
  const patient = patientContactData(value.patient);
  if (id === null || dueOn === null || patient === null) return null;
  if (status !== "scheduled" && status !== "contacted" && status !== "booked") return null;
  if (timing !== "overdue" && timing !== "due_today" && timing !== "upcoming") return null;
  return { id, status, due_on: dueOn, timing, patient };
}

function followUpData(value: unknown): FollowUp | null {
  if (!isRecord(value)) return null;
  const id = stringField(value, "id");
  const patientId = stringField(value, "patient_id");
  const dueOn = stringField(value, "due_on");
  const createdAt = stringField(value, "created_at");
  const status = value.status;
  const appointmentId = value.appointment_id;
  if (appointmentId !== null && typeof appointmentId !== "string") return null;
  if (id === null || patientId === null || dueOn === null || createdAt === null) return null;
  if (status !== "scheduled" && status !== "contacted" && status !== "booked") return null;
  return {
    id,
    patient_id: patientId,
    appointment_id: appointmentId,
    status,
    due_on: dueOn,
    created_at: createdAt,
  };
}
