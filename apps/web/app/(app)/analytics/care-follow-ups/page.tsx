import { requireUser } from "@/features/auth/current-user";
import { sessionCookieHeader } from "@/features/patients/session";
import { getCareAnalytics } from "@/features/analytics/care-client";
import { CareAnalyticsReport } from "@/features/analytics/care-report";
import { canReadAnalytics, type Filters } from "@/features/analytics/fetch-report";
import { AnalyticsLinks, FilterForm, InvalidFilters, Unavailable } from "@/features/analytics/filters";

export const dynamic = "force-dynamic";

const PATH = "/analytics/care-follow-ups";

export default async function CareAnalyticsPage({ searchParams }: { searchParams: Promise<Filters> }) {
  const user = await requireUser();
  if (!canReadAnalytics(user.roles)) {
    return (
      <section>
        <h1>Care and follow-up analytics</h1>
        <p role="alert">You do not have access to analytics.</p>
      </section>
    );
  }

  const filters = await searchParams;
  const result = await getCareAnalytics(await sessionCookieHeader(), filters);
  const report = result.kind === "ok" ? result.report : null;
  return (
    <section className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Care and follow-up analytics</h1>
        <p className="text-sm text-muted-foreground">Care and follow-up work opened, moved and finished.</p>
      </div>
      <AnalyticsLinks current={PATH} />
      <FilterForm action={PATH} filters={filters} range={report} />
      {result.kind === "invalid" ? <InvalidFilters /> : null}
      {result.kind === "unavailable" ? <Unavailable path={PATH} filters={filters} /> : null}
      {report ? <CareAnalyticsReport report={report} /> : null}
    </section>
  );
}
