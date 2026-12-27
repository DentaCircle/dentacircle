"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";

import { fetchConnection } from "@/features/messages/connection";
import { messageActor, messageState } from "@/features/messages/message-labels";
import { fetchWithTimeout } from "@/lib/api/transport";

import type { components } from "@/lib/api/schema";

type InboxPage = components["schemas"]["InboxPage"];
type Connection = components["schemas"]["ConnectionBody"];

export function Inbox({ timezone }: { timezone: string }) {
  const [page, setPage] = useState(1);
  const [data, setData] = useState<InboxPage | null>(null);
  const [connection, setConnection] = useState<Connection | null>(null);
  const [error, setError] = useState("");
  const loadSequence = useRef(0);

  const load = useCallback(async () => {
    // Answers can arrive out of order. Only the newest load may change the screen.
    const sequence = ++loadSequence.current;
    setError("");
    try {
      const options = { cache: "no-store" as const };
      const [response, status] = await Promise.all([
        fetchWithTimeout(`/api/messages?page=${page}`, options),
        fetchConnection(),
      ]);
      if (sequence !== loadSequence.current) return;
      if (!response.ok) {
        setError(response.status === 403
          ? "You do not have access to messages."
          : "Messages could not be loaded.");
        return;
      }
      setConnection(status);
      const nextData = await response.json() as InboxPage;
      if (sequence !== loadSequence.current) return;
      setData(nextData);
    } catch {
      if (sequence === loadSequence.current) setError("Messages could not be loaded.");
    }
  }, [page]);

  useEffect(() => { void load(); }, [load]);

  return (
    <section className="space-y-5">
      <h1 className="text-2xl font-semibold">Messages</h1>
      <p>WhatsApp test demo · Synthetic records and allowlisted test phones only.</p>
      <p>
        Connection: {connection?.status ?? "loading"}
        {connection && !connection.can_send_text ? " · Sending unavailable" : ""}
      </p>
      <button className="rounded border px-3 py-2" onClick={() => void load()}>Refresh</button>
      {error ? <p role="alert">{error}</p> : data === null ? <p>Loading messages…</p> :
        data.items.length === 0 ? <p>No conversations yet.</p> : (
          <ul className="space-y-3">
            {data.items.map((row) => (
              <li key={row.patient.id} className="rounded-lg border p-4">
                <Link className="font-semibold underline" href={`/patients/${row.patient.id}/messages`}>
                  {row.patient.full_name} · {row.patient.display_id}
                </Link>
                {row.patient.status === "inactive" ? <span> · Inactive</span> : null}
                {row.automation_state === "active" ? <span> · Booking available</span> : null}
                {row.automation_state === "needs_staff" ? <span> · Needs reception</span> : null}
                {row.automation_state === "staff_handling" ? <span> · Reception handling</span> : null}
                {row.automation_state === "stopped" ? <span> · Booking stopped</span> : null}
                <p className="whitespace-pre-wrap break-words">{row.latest_message.body}</p>
                <p className="text-sm text-muted-foreground">
                  {messageActor(row.latest_message)} · {messageState(row.latest_message)} · {row.message_count} messages · {new Date(row.latest_message.created_at).toLocaleString("en-IN", { timeZone: timezone })}
                </p>
              </li>
            ))}
          </ul>
        )}
      {data && data.total > data.page_size ? (
        <div className="flex gap-3">
          <button disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</button>
          <span>Page {page}</span>
          <button disabled={page * data.page_size >= data.total} onClick={() => setPage(page + 1)}>Next</button>
        </div>
      ) : null}
    </section>
  );
}
