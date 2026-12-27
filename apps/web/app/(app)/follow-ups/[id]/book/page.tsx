import { canBookAppointments } from "@/features/appointments/access";
import { loadBookingOptions } from "@/features/appointments/load-booking-options";
import { requireUser } from "@/features/auth/current-user";
import { canUseFollowUpQueue } from "@/features/follow-ups/access";
import { FollowUpBookPage } from "@/features/follow-ups/book-page";
import { sessionCookieHeader } from "@/features/patients/session";
import { listFollowUps, type FollowUpQueueItem } from "@/lib/api/client";
import { isForbidden } from "@/lib/api/errors";

export const dynamic = "force-dynamic";

type FollowUpBookRouteProps = {
  params: Promise<{ id: string }>;
};

export default async function FollowUpBookRoute({ params }: FollowUpBookRouteProps) {
  const { id } = await params;
  const user = await requireUser();
  if (!canUseFollowUpQueue(user.roles) || !canBookAppointments(user.roles)) {
    return <FollowUpBookPage status="forbidden" />;
  }
  const cookie = await sessionCookieHeader();
  const found = await findQueueItem(cookie, id);
  if (found === "forbidden") return <FollowUpBookPage status="forbidden" />;
  if (found === "error") return <FollowUpBookPage status="error" />;
  if (found === null || found.status === "booked") {
    return <FollowUpBookPage status="closed" />;
  }
  const options = await loadBookingOptions(cookie);
  if (options.status !== "ready") return <FollowUpBookPage status={options.status} />;
  return (
    <FollowUpBookPage
      status="ready"
      followUpId={found.id}
      patient={found.patient}
      today={options.today}
      clinicians={options.clinicians}
      types={options.types}
    />
  );
}

async function findQueueItem(
  cookie: string,
  followUpId: string,
): Promise<FollowUpQueueItem | null | "error" | "forbidden"> {
  let page = 1;
  for (;;) {
    const listed = await listFollowUps(cookie, page, "all", 100);
    if (!listed.ok) {
      if (isForbidden(listed.error)) return "forbidden";
      return "error";
    }
    const match = listed.data.items.find((item) => item.id === followUpId);
    if (match !== undefined) return match;
    if (listed.data.items.length === 0 || page * listed.data.page_size >= listed.data.total) {
      return null;
    }
    page += 1;
  }
}
