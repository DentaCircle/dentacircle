export const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"] as const;

/** An ISO date such as "2026-01-05" as "5 Jan 2026". Other text is returned as it is. */
export function formatDueOn(dueOn: string): string {
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(dueOn);
  if (match === null) return dueOn;
  const month = MONTHS[Number(match[2]) - 1];
  if (month === undefined) return dueOn;
  return `${Number(match[3])} ${month} ${match[1]}`;
}
