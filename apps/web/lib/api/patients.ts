import type { ApiResult } from "@/lib/api/errors";
import { isRecord, numberField, pageData, stringField } from "@/lib/api/parse";
import { cookieHeaders, getJson } from "@/lib/api/requests";
import type { components } from "@/lib/api/schema";

export type Patient = components["schemas"]["PatientResponse"];

export type PatientPage = components["schemas"]["PatientListResponse"];

export function listPatients(
  cookieHeader: string,
  page: number,
  query: string,
  status: string | null = null,
): Promise<ApiResult<PatientPage>> {
  const params = new URLSearchParams({ page: String(page), page_size: "20" });
  if (query !== "") params.set("q", query);
  if (status !== null && status !== "") params.set("status", status);
  return getJson(`/patients?${params.toString()}`, patientPageData, cookieHeaders(cookieHeader));
}

export function getPatient(cookieHeader: string, patientId: string): Promise<ApiResult<Patient>> {
  return getJson(`/patients/${encodeURIComponent(patientId)}`, patientData, cookieHeaders(cookieHeader));
}

function patientPageData(value: unknown): PatientPage | null {
  return pageData(value, patientData);
}

function patientData(value: unknown): Patient | null {
  if (!isRecord(value)) return null;
  const id = stringField(value, "id");
  const patientNumber = numberField(value, "patient_number");
  const displayId = stringField(value, "display_id");
  const fullName = stringField(value, "full_name");
  const phone = stringField(value, "phone");
  const createdAt = stringField(value, "created_at");
  const status = value.status;
  const dateOfBirth = value.date_of_birth;
  if (
    id === null ||
    patientNumber === null ||
    displayId === null ||
    fullName === null ||
    phone === null ||
    createdAt === null ||
    (status !== "active" && status !== "inactive") ||
    (dateOfBirth !== null && typeof dateOfBirth !== "string")
  ) {
    return null;
  }
  return {
    id,
    patient_number: patientNumber,
    display_id: displayId,
    full_name: fullName,
    phone,
    date_of_birth: dateOfBirth,
    status,
    created_at: createdAt,
  };
}
