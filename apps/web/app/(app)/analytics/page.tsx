import { requireUser } from "@/features/auth/current-user";
import { sessionCookieHeader } from "@/features/patients/session";
import { getAnalytics, type Filters } from "@/features/analytics/client";
import { AnalyticsLinks, FilterForm, InvalidFilters, Unavailable } from "@/features/analytics/filters";
import { AnalyticsReport } from "@/features/analytics/report";
import { canReadAnalytics } from "@/features/analytics/fetch-report";

export const dynamic = "force-dynamic";

export default async function AnalyticsPage({ searchParams }: { searchParams: Promise<Filters> }) {
  const user = await requireUser();
  if (!canReadAnalytics(user.roles)) {
    return (
      <section>
        <h1>Appointment analytics</h1>
        <p role="alert">You do not have access to analytics.</p>
      </section>
    );
  }

  const filters = await searchParams;
  const result = await getAnalytics(await sessionCookieHeader(), filters);
  const report = result.kind === "ok" ? result.report : null;
  return (
    <section className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Appointment analytics</h1>
        <p className="text-sm text-muted-foreground">Current appointment outcomes and recorded attendance.</p>
      </div>
      <AnalyticsLinks current="/analytics" />
      <FilterForm action="/analytics" filters={filters} range={report} />
      {result.kind === "invalid" ? <InvalidFilters /> : null}
      {result.kind === "unavailable" ? <Unavailable path="/analytics" filters={filters} /> : null}
      {report ? <AnalyticsReport report={report} /> : null}
    </section>
  );
}
