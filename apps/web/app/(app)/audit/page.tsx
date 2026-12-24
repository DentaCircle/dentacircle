import { requireUser } from "@/features/auth/current-user";
import { AuditFilterForm } from "@/features/audit/audit-filters";
import { AuditLog } from "@/features/audit/audit-log";
import { canReadAudit, cleanFilters } from "@/features/audit/client";
import { sessionCookieHeader } from "@/features/patients/session";
import { getClinicDay } from "@/lib/api/client";

export const dynamic = "force-dynamic";

type SearchParams = Record<string, string | string[] | undefined>;

export default async function AuditPage({ searchParams }: { searchParams: Promise<SearchParams> }) {
  const user = await requireUser();
  if (!canReadAudit(user.roles)) {
    return (
      <section>
        <h1 className="text-2xl font-semibold">Audit log</h1>
        <p role="alert">You do not have access.</p>
      </section>
    );
  }

  const filters = cleanFilters(await searchParams);
  const day = await getClinicDay(await sessionCookieHeader());
  return (
    <section className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Audit log</h1>
        <p className="text-sm text-muted-foreground">
          Who created, changed or removed clinic records, and when. The last 7 days unless you pick dates.
        </p>
      </div>
      <AuditFilterForm filters={filters} />
      {day.ok ? (
        <AuditLog key={JSON.stringify(filters)} filters={filters} timezone={day.data.timezone} />
      ) : (
        <p role="alert">Clinic details could not be loaded.</p>
      )}
    </section>
  );
}
