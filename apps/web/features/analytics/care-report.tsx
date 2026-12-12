import { CARE_STEPS, FOLLOW_UP_STEPS, type CareReport } from "@/features/analytics/care-client";
import { TrendBar } from "@/features/analytics/filters";

type Steps = CareReport["summary"];
type Bucket = CareReport["buckets"][number];
type CareStep = (typeof CARE_STEPS)[number];
type FollowUpStep = (typeof FOLLOW_UP_STEPS)[number];

const CARE_LABELS: Record<CareStep, string> = {
  added: "Added",
  started: "Started",
  completed: "Completed",
  cancelled: "Cancelled",
};
const FOLLOW_UP_LABELS: Record<FollowUpStep, string> = {
  opened: "Opened",
  contacted: "Contacted",
  booked: "Booked",
  returned: "Returned",
  completed: "Completed",
  cancelled: "Cancelled",
};

const TABLE_COLUMNS = [
  "From",
  "To",
  ...CARE_STEPS.map((step) => `Care ${CARE_LABELS[step].toLowerCase()}`),
  ...FOLLOW_UP_STEPS.map((step) => `Follow-ups ${FOLLOW_UP_LABELS[step].toLowerCase()}`),
];

export function CareAnalyticsReport({ report }: { report: CareReport }) {
  const { summary, buckets } = report;
  return (
    <>
      <OpenCareSection openCare={report.open_care} />
      <p className="text-sm">{report.from} to {report.to} · {report.timezone}</p>
      <Definitions />
      {isEmpty(summary) ? <p>No care or follow-up steps were recorded in this range.</p> : null}
      <SummarySection summary={summary} />
      <TrendSection buckets={buckets} />
      <PeriodTable buckets={buckets} />
    </>
  );
}

function OpenCareSection({ openCare }: { openCare: CareReport["open_care"] }) {
  const items: [string, number][] = [
    ["Care items planned now", openCare.planned],
    ["Care items started now", openCare.started],
    ["Patients with open care now", openCare.patients],
  ];
  return (
    <section aria-labelledby="open-care-heading">
      <h2 id="open-care-heading" className="text-xl font-semibold">Open care now</h2>
      <p className="text-sm text-muted-foreground">
        Current counts for active patients, on any plan. They do not change with the dates above.
      </p>
      <CountList items={items} />
    </section>
  );
}

function Definitions() {
  return (
    <div className="space-y-1 text-sm text-muted-foreground">
      <p>
        Counts are recorded steps. Each step counts on the clinic-local day it happened. Steps
        recorded before patient timelines began on 21 October 2026 are not included.
      </p>
      <p>
        Care counts items added, started, completed and cancelled, whether from a care session or
        a manual change. An item can go from planned straight to completed, so completed can be
        higher than started.
      </p>
      <p>
        Follow-ups count each step, not each follow-up: one booked twice counts two bookings.
        Returned means the booked visit was cancelled or missed and the follow-up went back to
        contacted. Due-date changes and recalls are not counted.
      </p>
    </div>
  );
}

function SummarySection({ summary }: { summary: Steps }) {
  return (
    <section aria-labelledby="period-heading" className="space-y-4">
      <h2 id="period-heading" className="text-xl font-semibold">Period summary</h2>
      <div>
        <h3 className="font-medium">Care items</h3>
        <CountList items={CARE_STEPS.map((step) => [CARE_LABELS[step], summary.care[step]])} />
      </div>
      <div>
        <h3 className="font-medium">Follow-ups</h3>
        <CountList
          items={FOLLOW_UP_STEPS.map((step) => [FOLLOW_UP_LABELS[step], summary.follow_ups[step]])}
        />
      </div>
    </section>
  );
}

function CountList({ items }: { items: [string, number][] }) {
  return (
    <dl className="mt-3 grid grid-cols-2 gap-4 sm:grid-cols-4 lg:grid-cols-6">
      {items.map(([label, value]) => (
        <div key={label}>
          <dt className="text-sm text-muted-foreground">{label}</dt>
          <dd className="text-xl font-semibold tabular-nums">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

function TrendSection({ buckets }: { buckets: Bucket[] }) {
  // One scale for both bars, so the two completed counts compare directly.
  const max = Math.max(1, ...buckets.flatMap((bucket) => [bucket.care.completed, bucket.follow_ups.completed]));
  return (
    <section aria-labelledby="care-trend-heading">
      <h2 id="care-trend-heading" className="text-xl font-semibold">Completed trend</h2>
      <p className="text-sm">
        Bars show care items completed and follow-ups completed; exact counts appear in the table.
      </p>
      <div className="mt-3 max-h-96 space-y-2 overflow-auto">
        {buckets.map((bucket) => (
          <div key={bucket.from} className="grid grid-cols-1 items-center gap-2 text-sm sm:grid-cols-[8rem_1fr]">
            <span>{bucket.from}</span>
            <div className="space-y-1">
              <TrendBar label="Care items" value={bucket.care.completed} max={max} color="bg-primary" />
              <TrendBar label="Follow-ups" value={bucket.follow_ups.completed} max={max} color="bg-slate-400" />
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}

function PeriodTable({ buckets }: { buckets: Bucket[] }) {
  return (
    <section aria-labelledby="care-table-heading">
      <h2 id="care-table-heading" className="text-xl font-semibold">Period details</h2>
      <p className="text-sm text-muted-foreground">Scroll horizontally to see all columns.</p>
      <div
        className="overflow-x-auto"
        role="region"
        aria-label="Care and follow-up period table, scroll horizontally"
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
              <tr className="border-t" key={bucket.from}>
                <th scope="row" className="p-2">{bucket.from}</th>
                <td className="p-2">{bucket.to}</td>
                {CARE_STEPS.map((step) => (
                  <td className="p-2 tabular-nums" key={`care-${step}`}>{bucket.care[step]}</td>
                ))}
                {FOLLOW_UP_STEPS.map((step) => (
                  <td className="p-2 tabular-nums" key={`follow-${step}`}>{bucket.follow_ups[step]}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function isEmpty(summary: Steps): boolean {
  return [...Object.values(summary.care), ...Object.values(summary.follow_ups)].every((value) => value === 0);
}
