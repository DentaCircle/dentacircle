import { canBookAppointments } from "@/features/appointments/access";
import { loadBookingOptions } from "@/features/appointments/load-booking-options";
import { requireUser } from "@/features/auth/current-user";
import { sessionCookieHeader } from "@/features/patients/session";
import { canUseRecallQueue } from "@/features/recalls/access";
import { RecallBookPage } from "@/features/recalls/book-page";
import { getRecall } from "@/lib/api/client";
import { isForbidden, isNotFound } from "@/lib/api/errors";

export const dynamic = "force-dynamic";

type RecallBookRouteProps = {
  params: Promise<{ id: string }>;
};

export default async function RecallBookRoute({ params }: RecallBookRouteProps) {
  const { id } = await params;
  const user = await requireUser();
  if (!canUseRecallQueue(user.roles) || !canBookAppointments(user.roles)) {
    return <RecallBookPage status="forbidden" />;
  }
  const cookie = await sessionCookieHeader();
  const found = await getRecall(cookie, id);
  if (!found.ok) {
    if (isForbidden(found.error)) {
      return <RecallBookPage status="forbidden" />;
    }
    if (isNotFound(found.error)) {
      return <RecallBookPage status="closed" />;
    }
    return <RecallBookPage status="error" />;
  }
  if (found.data.status === "booked") {
    return <RecallBookPage status="closed" />;
  }
  const options = await loadBookingOptions(cookie);
  if (options.status !== "ready") return <RecallBookPage status={options.status} />;
  return (
    <RecallBookPage
      status="ready"
      recallId={found.data.id}
      patient={found.data.patient}
      today={options.today}
      clinicians={options.clinicians}
      types={options.types}
    />
  );
}
