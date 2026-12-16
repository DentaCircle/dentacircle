import type { AuditFilters } from "@/features/audit/client";
import { ACTIONS, RECORD_TYPES } from "@/features/audit/labels";

// A plain GET form: applying filters loads a new URL, so old rows never stay on screen.
export function AuditFilterForm({ filters }: { filters: AuditFilters }) {
  return (
    <form action="/audit" className="flex flex-wrap items-end gap-3">
      <label className="grid gap-1">
        From
        <input className="rounded border px-3 py-2" type="date" name="from" defaultValue={filters.from} />
      </label>
      <label className="grid gap-1">
        To
        <input className="rounded border px-3 py-2" type="date" name="to" defaultValue={filters.to} />
      </label>
      <label className="grid gap-1">
        Record type
        <select className="rounded border px-3 py-2" name="entity_type" defaultValue={filters.entity_type ?? ""}>
          <option value="">All record types</option>
          {RECORD_TYPES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select>
      </label>
      <label className="grid gap-1">
        Action
        <select className="rounded border px-3 py-2" name="action" defaultValue={filters.action ?? ""}>
          <option value="">All actions</option>
          {ACTIONS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select>
      </label>
      <button className="rounded bg-primary px-4 py-2 text-primary-foreground" type="submit">Apply</button>
    </form>
  );
}
