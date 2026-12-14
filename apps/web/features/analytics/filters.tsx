import Link from "next/link";
import type { Filters } from "@/features/analytics/fetch-report";

const PAGES = [
  { href: "/analytics", label: "Appointment analytics" },
  { href: "/analytics/care-follow-ups", label: "Care and follow-up analytics" },
] as const;

export type AnalyticsPath = (typeof PAGES)[number]["href"];

/** Links to the other analytics pages. */
export function AnalyticsLinks({ current }: { current: AnalyticsPath }) {
  return (
    <nav aria-label="Other analytics" className="flex flex-wrap gap-4 text-sm">
      {PAGES.filter(({ href }) => href !== current).map(({ href, label }) => (
        <Link key={href} href={href} className="font-medium text-primary underline">{label}</Link>
      ))}
    </nav>
  );
}

// A plain GET form: applying filters loads a new URL, so an old report never stays on screen.
export function FilterForm({
  action,
  filters,
  range,
}: {
  action: AnalyticsPath;
  filters: Filters;
  range: { from: string; to: string } | null;
}) {
  return (
    <form action={action} className="flex flex-wrap items-end gap-3">
      <label className="grid gap-1">
        From
        <input className="rounded border px-3 py-2" type="date" name="from" defaultValue={filters.from ?? range?.from} />
      </label>
      <label className="grid gap-1">
        To
        <input className="rounded border px-3 py-2" type="date" name="to" defaultValue={filters.to ?? range?.to} />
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

export function InvalidFilters() {
  return <p role="alert">Choose both dates, up to 366 days ending today or earlier, and a valid grouping.</p>;
}

export function Unavailable({ path, filters }: { path: AnalyticsPath; filters: Filters }) {
  return (
    <div role="alert">
      <p>Analytics are unavailable.</p>
      <Link className="underline" href={retryHref(path, filters)}>Retry</Link>
    </div>
  );
}

function retryHref(path: AnalyticsPath, filters: Filters): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) {
    if (typeof value === "string") params.set(key, value);
  }
  return `${path}?${params}`;
}

/** One labelled bar with its exact count, so the trend never relies on colour alone. */
export function TrendBar({ label, value, max, color }: { label: string; value: number; max: number; color: string }) {
  const width = `${(value / max) * 100}%`;
  return (
    <div className="flex items-center gap-2">
      <span className="w-24">{label}</span>
      <div className="flex-1">
        <div className={`h-2 ${color}`} style={{ width }} />
      </div>
      <span className="tabular-nums">{value}</span>
    </div>
  );
}
