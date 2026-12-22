"use client";

import { useCallback, useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { fetchAuditPage, type AuditFilters, type AuditItem } from "@/features/audit/client";
import { actionLabel, actorLabel, clinicTime, fieldsLabel, recordLabel, shortId } from "@/features/audit/labels";

type State =
  | { kind: "loading" }
  | { kind: "ready"; items: AuditItem[]; cursor: string | null; more: "idle" | "loading" | "failed" }
  | { kind: "invalid" }
  | { kind: "forbidden" }
  | { kind: "unavailable" };

export function AuditLog({ filters, timezone }: { filters: AuditFilters; timezone: string }) {
  const [state, setState] = useState<State>({ kind: "loading" });

  const loadFirst = useCallback(async () => {
    setState({ kind: "loading" });
    const result = await fetchAuditPage(filters, null);
    setState(result.kind === "ok"
      ? { kind: "ready", items: result.page.items, cursor: result.page.next_cursor, more: "idle" }
      : result);
  }, [filters]);

  useEffect(() => { void loadFirst(); }, [loadFirst]);

  async function loadMore() {
    if (state.kind !== "ready" || state.cursor === null) return;
    const current = state;
    setState({ ...current, more: "loading" });
    const result = await fetchAuditPage(filters, current.cursor);
    if (result.kind === "forbidden") {
      setState(result);
      return;
    }
    setState(result.kind === "ok"
      ? { kind: "ready", items: [...current.items, ...result.page.items], cursor: result.page.next_cursor, more: "idle" }
      : { ...current, more: "failed" });
  }

  if (state.kind === "loading") return <p role="status">Loading audit events…</p>;
  if (state.kind === "forbidden") return <p role="alert">You do not have access.</p>;
  if (state.kind === "invalid") {
    return <p role="alert">Choose both dates, up to 366 days ending today or earlier, and a listed record type and action.</p>;
  }
  if (state.kind === "unavailable") {
    return (
      <div role="alert" className="space-y-2">
        <p>The audit log could not be loaded.</p>
        <Button type="button" variant="outline" onClick={() => void loadFirst()}>Retry</Button>
      </div>
    );
  }
  if (state.items.length === 0) return <p>No audit events in this range</p>;
  return (
    <div className="space-y-4">
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b">
              <th className="py-2 pr-3 font-medium" scope="col">Time ({timezone})</th>
              <th className="py-2 pr-3 font-medium" scope="col">Who</th>
              <th className="py-2 pr-3 font-medium" scope="col">Record type</th>
              <th className="py-2 pr-3 font-medium" scope="col">Record ID</th>
              <th className="py-2 pr-3 font-medium" scope="col">Action</th>
              <th className="py-2 font-medium" scope="col">Changed fields</th>
            </tr>
          </thead>
          <tbody>
            {state.items.map((item) => (
              <tr key={item.id} className="border-b align-top">
                <td className="py-2 pr-3 whitespace-nowrap">{clinicTime(item.occurred_at, timezone)}</td>
                <td className="py-2 pr-3">{actorLabel(item.actor)}</td>
                <td className="py-2 pr-3">{recordLabel(item.entity_type)}</td>
                <td className="py-2 pr-3 font-mono">
                  <abbr title={item.entity_id} className="no-underline">{shortId(item.entity_id)}</abbr>
                </td>
                <td className="py-2 pr-3">{actionLabel(item.action)}</td>
                <td className="py-2">{fieldsLabel(item.changed_fields)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {state.more === "failed" ? <p role="alert">More audit events could not be loaded.</p> : null}
      {state.cursor === null ? null : (
        <Button type="button" variant="outline" disabled={state.more === "loading"} onClick={() => void loadMore()}>
          {state.more === "loading" ? "Loading…" : "Load more"}
        </Button>
      )}
    </div>
  );
}
