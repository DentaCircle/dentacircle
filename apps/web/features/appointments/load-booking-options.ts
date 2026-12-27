import type { BookChoice } from "@/features/appointments/choice-field";
import { clinicToday } from "@/features/appointments/wall-time";
import { getClinicDay, listAppointmentTypes, listClinicians } from "@/lib/api/client";

export type BookingOptions =
  | { status: "error" | "no-clinicians" | "no-types" }
  | { status: "ready"; clinicians: BookChoice[]; types: BookChoice[]; today: string };

/** What every booking form needs. Call it only once the patient, follow-up or recall was found. */
export async function loadBookingOptions(cookie: string): Promise<BookingOptions> {
  const [clinicians, types, day] = await Promise.all([
    listClinicians(cookie),
    listAppointmentTypes(cookie),
    getClinicDay(cookie),
  ]);
  if (!clinicians.ok || !types.ok || !day.ok) return { status: "error" };
  if (clinicians.data.length === 0) return { status: "no-clinicians" };
  if (types.data.length === 0) return { status: "no-types" };
  let today: string;
  try {
    today = clinicToday(day.data.timezone);
  } catch {
    return { status: "error" };
  }
  return {
    status: "ready",
    clinicians: clinicians.data.map((row) => ({ id: row.id, label: row.full_name })),
    types: types.data.map((row) => ({ id: row.id, label: row.name })),
    today,
  };
}
