import type { ApiResult } from "@/lib/api/errors";
import { idNameData, isRecord, listData, partyData, stringField } from "@/lib/api/parse";
import { cookieHeaders, getJson, sendJson } from "@/lib/api/requests";

export type ClinicianOption = { id: string; full_name: string };

export type AppointmentTypeOption = { id: string; name: string };

export type ClinicDayOption = { timezone: string };

export type UpcomingVisit = {
  id: string;
  starts_at: string;
  ends_at: string;
  status: string;
  clinician: { id: string; full_name: string };
  appointment_type: { id: string; name: string };
};

export function listClinicians(cookieHeader: string): Promise<ApiResult<ClinicianOption[]>> {
  return getJson("/clinicians", clinicianListData, cookieHeaders(cookieHeader));
}

export function listAppointmentTypes(cookieHeader: string): Promise<ApiResult<AppointmentTypeOption[]>> {
  return getJson("/appointment-types", appointmentTypeListData, cookieHeaders(cookieHeader));
}

export function getClinicDay(cookieHeader: string): Promise<ApiResult<ClinicDayOption>> {
  return getJson("/clinic/day", clinicDayData, cookieHeaders(cookieHeader));
}

export type CalendarVisit = {
  id: string;
  starts_at: string;
  ends_at: string;
  status: string;
  patient: { id: string; full_name: string; display_id: string; status?: string };
  clinician: { id: string; full_name: string };
  appointment_type: { id: string; name: string };
};

export function getAppointment(
  cookieHeader: string,
  appointmentId: string,
): Promise<ApiResult<CalendarVisit>> {
  return getJson(
    `/appointments/${encodeURIComponent(appointmentId)}`,
    calendarVisitData,
    cookieHeaders(cookieHeader),
  );
}

export function listAppointments(
  cookieHeader: string,
  rangeFrom: string,
  rangeTo: string,
  clinicianId: string | null,
): Promise<ApiResult<CalendarVisit[]>> {
  const params = new URLSearchParams({ from: rangeFrom, to: rangeTo });
  if (clinicianId !== null && clinicianId !== "") params.set("clinician_id", clinicianId);
  return getJson(`/appointments?${params.toString()}`, calendarListData, cookieHeaders(cookieHeader));
}

export type AppointmentStatusTarget = "arrived" | "in_progress" | "completed" | "no_show";

export function changeAppointmentStatus(
  appointmentId: string,
  status: AppointmentStatusTarget,
  followUpDueOn?: string,
): Promise<ApiResult<null>> {
  const body: { status: AppointmentStatusTarget; follow_up_due_on?: string } = { status };
  if (followUpDueOn !== undefined && followUpDueOn !== "") body.follow_up_due_on = followUpDueOn;
  return sendJson("POST", `/api/appointments/${encodeURIComponent(appointmentId)}/status`, body);
}

export function listUpcomingAppointments(
  cookieHeader: string,
  patientId: string,
): Promise<ApiResult<UpcomingVisit[]>> {
  return getJson(
    `/patients/${encodeURIComponent(patientId)}/appointments`,
    upcomingListData,
    cookieHeaders(cookieHeader),
  );
}

function clinicianListData(value: unknown): ClinicianOption[] | null {
  return listData(value, partyData);
}

function appointmentTypeListData(value: unknown): AppointmentTypeOption[] | null {
  return listData(value, idNameData);
}

function clinicDayData(value: unknown): ClinicDayOption | null {
  if (!isRecord(value)) return null;
  const timezone = stringField(value, "timezone");
  if (timezone === null || timezone === "") return null;
  return { timezone };
}

function calendarListData(value: unknown): CalendarVisit[] | null {
  return listData(value, calendarVisitData);
}

function calendarVisitData(value: unknown): CalendarVisit | null {
  if (!isRecord(value)) return null;
  const id = stringField(value, "id");
  const startsAt = stringField(value, "starts_at");
  const endsAt = stringField(value, "ends_at");
  const status = stringField(value, "status");
  const patient = patientSummaryData(value.patient);
  const clinician = partyData(value.clinician);
  const appointmentType = idNameData(value.appointment_type);
  if (id === null || startsAt === null || endsAt === null || status === null) return null;
  if (patient === null || clinician === null || appointmentType === null) return null;
  return {
    id,
    starts_at: startsAt,
    ends_at: endsAt,
    status,
    patient,
    clinician,
    appointment_type: appointmentType,
  };
}

function patientSummaryData(
  value: unknown,
): { id: string; full_name: string; display_id: string; status?: string } | null {
  if (!isRecord(value)) return null;
  const id = stringField(value, "id");
  const fullName = stringField(value, "full_name");
  const displayId = stringField(value, "display_id");
  if (id === null || fullName === null || displayId === null) return null;
  const status = stringField(value, "status");
  return { id, full_name: fullName, display_id: displayId, ...(status === null ? {} : { status }) };
}

function upcomingListData(value: unknown): UpcomingVisit[] | null {
  return listData(value, upcomingData);
}

function upcomingData(value: unknown): UpcomingVisit | null {
  if (!isRecord(value)) return null;
  const id = stringField(value, "id");
  const startsAt = stringField(value, "starts_at");
  const endsAt = stringField(value, "ends_at");
  const status = stringField(value, "status");
  const clinician = partyData(value.clinician);
  const appointmentType = idNameData(value.appointment_type);
  if (id === null || startsAt === null || endsAt === null || status === null) return null;
  if (clinician === null || appointmentType === null) return null;
  return {
    id,
    starts_at: startsAt,
    ends_at: endsAt,
    status,
    clinician,
    appointment_type: appointmentType,
  };
}
