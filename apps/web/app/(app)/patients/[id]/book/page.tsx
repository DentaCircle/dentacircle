import { canBookAppointments } from "@/features/appointments/access";
import { BookPage } from "@/features/appointments/book-page";
import { loadBookingOptions } from "@/features/appointments/load-booking-options";
import { requireUser } from "@/features/auth/current-user";
import { sessionCookieHeader } from "@/features/patients/session";
import { getPatient } from "@/lib/api/client";
import { isForbidden, isNotFound } from "@/lib/api/errors";

export const dynamic = "force-dynamic";

type BookAppointmentPageProps = {
  params: Promise<{ id: string }>;
};

export default async function BookAppointmentPage({ params }: BookAppointmentPageProps) {
  const { id } = await params;
  const user = await requireUser();
  if (!canBookAppointments(user.roles)) return <BookPage status="forbidden" />;
  const cookie = await sessionCookieHeader();
  const patient = await getPatient(cookie, id);
  if (!patient.ok) {
    if (isNotFound(patient.error)) return <BookPage status="not-found" />;
    if (isForbidden(patient.error)) return <BookPage status="forbidden" />;
    return <BookPage status="error" />;
  }
  if (patient.data.status === "inactive") return <BookPage status="inactive" />;
  const options = await loadBookingOptions(cookie);
  if (options.status !== "ready") return <BookPage status={options.status} />;
  return (
    <BookPage
      status="ready"
      patientId={patient.data.id}
      patient={patient.data}
      today={options.today}
      clinicians={options.clinicians}
      types={options.types}
    />
  );
}
