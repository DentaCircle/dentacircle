import Link from "next/link";
import { requireUser } from "@/features/auth/current-user";
import { sessionCookieHeader } from "@/features/patients/session";
import { getAnalytics, type Filters, type Report } from "@/features/analytics/client";
import { AnalyticsReport } from "@/features/analytics/report";

export const dynamic = "force-dynamic";

const ANALYTICS_ROLES = ["receptionist", "clinician", "clinic_admin"];

export default async function AnalyticsPage({ searchParams }: { searchParams: Promise<Filters> }) {
  const user = await requireUser();
  if (!user.roles.some((role) => ANALYTICS_ROLES.includes(role))) {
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
      <FilterForm filters={filters} report={report} />
      {result.kind === "invalid" ? (
        <p role="alert">Choose both dates, up to 366 days ending today or earlier, and a valid grouping.</p>
      ) : null}
      {result.kind === "unavailable" ? <Unavailable filters={filters} /> : null}
      {report ? <AnalyticsReport report={report} /> : null}
    </section>
  );
}

// A plain GET form: applying filters loads a new URL, so an old report never stays on screen.
function FilterForm({ filters, report }: { filters: Filters; report: Report | null }) {
  return (
    <form action="/analytics" className="flex flex-wrap items-end gap-3">
      <label className="grid gap-1">
        From
        <input className="rounded border px-3 py-2" type="date" name="from" defaultValue={filters.from ?? report?.from} />
      </label>
      <label className="grid gap-1">
        To
        <input className="rounded border px-3 py-2" type="date" name="to" defaultValue={filters.to ?? report?.to} />
      </label>
      <label className="grid gap-1">
        Group by
        <select className="rounded border px-3 py-2" name="group_by" defaultValue={filters.group_by ?? "day"}>
          <option value="day">Day</option>
          <option value="week">Week</option>
          <option value="month">Month</option>
        </select>
      </label>
      <button className="rounded bg-primary px-4 py-2 text-primary-foreground" type="submit">Apply</button>
    </form>
  );
}

function Unavailable({ filters }: { filters: Filters }) {
  return (
    <div role="alert">
      <p>Analytics are unavailable.</p>
      <Link className="underline" href={retryHref(filters)}>Retry</Link>
    </div>
  );
}

function retryHref(filters: Filters): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) {
    if (typeof value === "string") params.set(key, value);
  }
  return `/analytics?${params}`;
}
