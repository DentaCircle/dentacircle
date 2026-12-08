import type { Report } from "@/features/analytics/client";

type Metrics = Report["summary"];
type Bucket = Report["buckets"][number];
type Status = keyof Metrics["status_counts"];

const STATUS_LABELS: Record<Status, string> = {
  scheduled: "Scheduled",
  arrived: "Arrived",
  in_progress: "In progress",
  completed: "Completed",
  cancelled: "Cancelled",
  no_show: "No-show",
};
const STATUSES = Object.keys(STATUS_LABELS) as Status[];

const TABLE_COLUMNS = [
  "From",
  "To",
  "Appointments",
  ...Object.values(STATUS_LABELS),
  "Footfall",
  "Attended patients",
  "New",
  "Returning",
];

export function AnalyticsReport({ report }: { report: Report }) {
  const { summary, buckets } = report;
  return (
    <>
      <p className="text-sm">{report.from} to {report.to} · {report.timezone}</p>
      <p className="text-sm text-muted-foreground">
        Footfall counts visits currently arrived, in progress or completed. New and returning
        patients are based on first recorded attendance, not proof of a first-ever visit. Patient
        counts across periods must not be summed; appointments and footfall do sum to the totals.
      </p>
      {summary.appointments === 0 ? <p>No appointments in this range.</p> : null}
      <SummarySection summary={summary} />
      <TrendSection buckets={buckets} />
      <PeriodTable buckets={buckets} />
    </>
  );
}

function SummarySection({ summary }: { summary: Metrics }) {
  const items: [string, number][] = [
    ["Appointments", summary.appointments],
    ["Footfall", summary.footfall],
    ["Attended patients", summary.unique_attended_patients],
    ["New patients", summary.new_patients],
    ["Returning patients", summary.returning_patients],
    ...STATUSES.map((status): [string, number] => [
      STATUS_LABELS[status],
      summary.status_counts[status],
    ]),
  ];
  return (
    <section aria-labelledby="summary-heading">
      <h2 id="summary-heading" className="text-xl font-semibold">Summary</h2>
      <dl className="mt-3 grid grid-cols-2 gap-4 sm:grid-cols-4">
        {items.map(([label, value]) => (
          <div key={label}>
            <dt className="text-sm text-muted-foreground">{label}</dt>
            <dd className="text-xl font-semibold tabular-nums">{value}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

function TrendSection({ buckets }: { buckets: Bucket[] }) {
  // Both bars share one scale so footfall is visibly a part of appointments.
  const max = Math.max(1, ...buckets.map((bucket) => bucket.appointments));
  return (
    <section aria-labelledby="trend-heading">
      <h2 id="trend-heading" className="text-xl font-semibold">Appointment and footfall trend</h2>
      <p className="text-sm">Bars show appointments and footfall; exact counts appear in the table.</p>
      <div className="mt-3 max-h-96 space-y-2 overflow-auto">
        {buckets.map((bucket) => (
          <div
            key={bucket.from}
            className="grid grid-cols-1 items-center gap-2 text-sm sm:grid-cols-[8rem_1fr]"
          >
            <span>{bucket.from}</span>
            <div className="space-y-1">
              <TrendBar label="Appointments" value={bucket.appointments} max={max} color="bg-slate-400" />
              <TrendBar label="Footfall" value={bucket.footfall} max={max} color="bg-primary" />
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}

function TrendBar({ label, value, max, color }: { label: string; value: number; max: number; color: string }) {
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

function PeriodTable({ buckets }: { buckets: Bucket[] }) {
  return (
    <section aria-labelledby="table-heading">
      <h2 id="table-heading" className="text-xl font-semibold">Period details</h2>
      <p className="text-sm text-muted-foreground">Scroll horizontally to see all columns.</p>
      <div
        className="overflow-x-auto"
        role="region"
        aria-label="Period details table, scroll horizontally"
        tabIndex={0}
      >
        <table className="w-full min-w-max text-left text-sm">
          <thead>
            <tr>
              {TABLE_COLUMNS.map((label) => (
                <th className="p-2" scope="col" key={label}>{label}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {buckets.map((bucket) => (
              <PeriodRow key={bucket.from} bucket={bucket} />
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function PeriodRow({ bucket }: { bucket: Bucket }) {
  return (
    <tr className="border-t">
      <th scope="row" className="p-2">{bucket.from}</th>
      <td className="p-2">{bucket.to}</td>
      <td className="p-2">{bucket.appointments}</td>
      {STATUSES.map((status) => (
        <td className="p-2" key={status}>{bucket.status_counts[status]}</td>
      ))}
      <td className="p-2">{bucket.footfall}</td>
      <td className="p-2">{bucket.unique_attended_patients}</td>
      <td className="p-2">{bucket.new_patients}</td>
      <td className="p-2">{bucket.returning_patients}</td>
    </tr>
  );
}
