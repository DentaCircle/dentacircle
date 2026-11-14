import type { Report } from "@/features/analytics/client";

const labels = { scheduled: "Scheduled", arrived: "Arrived", in_progress: "In progress", completed: "Completed", cancelled: "Cancelled", no_show: "No-show" } as const;
export function AnalyticsReport({ report }: { report: Report }) {
  const { summary, buckets } = report;
  const max = Math.max(1, ...buckets.map((bucket) => bucket.appointments));
  return <>
    <p className="text-sm">{report.from} to {report.to} · {report.timezone}</p>
    <p className="text-sm text-muted-foreground">Footfall counts visits currently arrived, in progress or completed. New and returning patients are based on first recorded attendance, not proof of a first-ever visit. Patient counts across periods must not be summed; appointments and footfall do sum to the totals.</p>
    {summary.appointments === 0 ? <p>No appointments in this range.</p> : null}
    <section aria-labelledby="summary-heading"><h2 id="summary-heading" className="text-xl font-semibold">Summary</h2>
      <dl className="mt-3 grid grid-cols-2 gap-4 sm:grid-cols-4">
        {Object.entries({ Appointments: summary.appointments, Footfall: summary.footfall, "Attended patients": summary.unique_attended_patients, "New patients": summary.new_patients, "Returning patients": summary.returning_patients, ...Object.fromEntries(Object.entries(summary.status_counts).map(([key, value]) => [labels[key as keyof typeof labels], value])) }).map(([label, value]) => <div key={label}><dt className="text-sm text-muted-foreground">{label}</dt><dd className="text-xl font-semibold tabular-nums">{value}</dd></div>)}
      </dl>
    </section>
    <section aria-labelledby="trend-heading"><h2 id="trend-heading" className="text-xl font-semibold">Appointment and footfall trend</h2><p className="text-sm">Bars show appointments and footfall; exact counts appear in the table.</p>
      <div className="mt-3 max-h-96 space-y-2 overflow-auto">{buckets.map((b) => <div key={b.from} className="grid grid-cols-1 items-center gap-2 text-sm sm:grid-cols-[8rem_1fr]"><span>{b.from}</span><div className="space-y-1"><div className="flex items-center gap-2"><span className="w-24">Appointments</span><div className="flex-1"><div className="h-2 bg-slate-400" style={{ width: `${b.appointments / max * 100}%` }} /></div><span className="tabular-nums">{b.appointments}</span></div><div className="flex items-center gap-2"><span className="w-24">Footfall</span><div className="flex-1"><div className="h-2 bg-primary" style={{ width: `${b.footfall / max * 100}%` }} /></div><span className="tabular-nums">{b.footfall}</span></div></div></div>)}</div>
    </section>
    <section aria-labelledby="table-heading"><h2 id="table-heading" className="text-xl font-semibold">Period details</h2><p className="text-sm text-muted-foreground">Scroll horizontally to see all columns.</p><div className="overflow-x-auto" role="region" aria-label="Period details table, scroll horizontally" tabIndex={0}><table className="w-full min-w-max text-left text-sm"><thead><tr>{["From", "To", "Appointments", ...Object.values(labels), "Footfall", "Attended patients", "New", "Returning"].map((label) => <th className="p-2" scope="col" key={label}>{label}</th>)}</tr></thead><tbody>{buckets.map((b) => <tr className="border-t" key={b.from}><th scope="row" className="p-2">{b.from}</th><td className="p-2">{b.to}</td><td className="p-2">{b.appointments}</td>{Object.keys(labels).map((key) => <td className="p-2" key={key}>{b.status_counts[key as keyof typeof labels]}</td>)}<td className="p-2">{b.footfall}</td><td className="p-2">{b.unique_attended_patients}</td><td className="p-2">{b.new_patients}</td><td className="p-2">{b.returning_patients}</td></tr>)}</tbody></table></div></section>
  </>;
}
