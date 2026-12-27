import { documentAppointmentData, type DocumentAppointmentLink } from "@/lib/api/documents";
import type { ApiResult } from "@/lib/api/errors";
import {
  idNameData,
  isLabWorkStatus,
  isRecord,
  type LabWorkStatus,
  pageData,
  patientContactData,
  stringField,
} from "@/lib/api/parse";
import { cookieHeaders, getJson, sendJson } from "@/lib/api/requests";

export type LabWorkListView = "open" | "all";

export type LabWorkItem = {
  id: string;
  status: LabWorkStatus;
  title: string;
  expected_on: string | null;
  overdue: boolean;
  appointment: DocumentAppointmentLink | null;
  patient: { id: string; display_id: string; full_name: string; phone: string };
  created_at: string;
  created_by: { id: string; name: string };
};

export type LabWorkPage = {
  items: LabWorkItem[];
  total: number;
  page: number;
  page_size: number;
};

export function getLabWork(
  cookieHeader: string,
  labWorkId: string,
): Promise<ApiResult<LabWorkItem>> {
  return getJson(
    `/lab-work/${encodeURIComponent(labWorkId)}`,
    labWorkItemData,
    cookieHeaders(cookieHeader),
  );
}

export function listPatientLabWork(
  cookieHeader: string,
  patientId: string,
  page: number,
  pageSize = 20,
): Promise<ApiResult<LabWorkPage>> {
  const params = new URLSearchParams({
    page: String(page),
    page_size: String(pageSize),
  });
  return getJson(
    `/patients/${encodeURIComponent(patientId)}/lab-work?${params.toString()}`,
    labWorkPageData,
    cookieHeaders(cookieHeader),
  );
}

export function listClinicLabWork(
  cookieHeader: string,
  view: LabWorkListView,
  page: number,
  pageSize = 20,
): Promise<ApiResult<LabWorkPage>> {
  const params = new URLSearchParams({
    view,
    page: String(page),
    page_size: String(pageSize),
  });
  return getJson(`/lab-work?${params.toString()}`, labWorkPageData, cookieHeaders(cookieHeader));
}

export function createLabWork(
  patientId: string,
  title: string,
  expectedOn: string,
): Promise<ApiResult<null>> {
  const body: { title: string; expected_on?: string } = { title };
  if (expectedOn !== "") body.expected_on = expectedOn;
  return sendJson("POST", `/api/patients/${encodeURIComponent(patientId)}/lab-work`, body);
}

export function changeLabWorkStatus(
  labWorkId: string,
  status: "ready" | "collected" | "cancelled",
): Promise<ApiResult<null>> {
  return sendJson("POST", `/api/lab-work/${encodeURIComponent(labWorkId)}/status`, { status });
}

function labWorkPageData(value: unknown): LabWorkPage | null {
  return pageData(value, labWorkItemData);
}

function labWorkItemData(value: unknown): LabWorkItem | null {
  if (!isRecord(value)) return null;
  const id = stringField(value, "id");
  const title = stringField(value, "title");
  const createdAt = stringField(value, "created_at");
  const status = value.status;
  if (id === null || title === null || createdAt === null || !isLabWorkStatus(status)) return null;
  if (typeof value.overdue !== "boolean") return null;
  const expectedOn = value.expected_on;
  if (expectedOn !== null && typeof expectedOn !== "string") return null;
  const appointment = documentAppointmentData(value.appointment);
  const patient = patientContactData(value.patient);
  const createdBy = idNameData(value.created_by);
  if (appointment === undefined || patient === null || createdBy === null) return null;
  return {
    id,
    status,
    title,
    expected_on: expectedOn,
    overdue: value.overdue,
    appointment,
    patient,
    created_at: createdAt,
    created_by: createdBy,
  };
}
