import Link from "next/link";

import { Pagination } from "@/components/pagination";
import { inventoryItemHref } from "@/features/inventory/links";
import type { HistoryView } from "@/features/inventory/rows";

export function HistoryPanel({ itemId, history }: { itemId: string; history: HistoryView }) {
  return (
    <section className="flex flex-col gap-3">
      <h2 className="text-lg font-medium">History</h2>
      {history.status === "error" ? (
        <p role="alert">Stock history could not be loaded.</p>
      ) : null}
      {history.status === "empty" ? <p>No stock movements yet.</p> : null}
      {history.status === "ready" ? (
        <>
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b">
                <th className="py-2 pr-3 font-medium" scope="col">
                  Type
                </th>
                <th className="py-2 pr-3 font-medium" scope="col">
                  Reason
                </th>
                <th className="py-2 pr-3 font-medium" scope="col">
                  Change
                </th>
                <th className="py-2 pr-3 font-medium" scope="col">
                  Batch
                </th>
                <th className="py-2 pr-3 font-medium" scope="col">
                  Who
                </th>
                <th className="py-2 font-medium" scope="col">
                  When
                </th>
              </tr>
            </thead>
            <tbody>
              {history.rows.map((row) => (
                <tr key={row.id} className="border-b">
                  <td className="py-2 pr-3">
                    {row.visitHref === null ? (
                      row.typeLabel
                    ) : (
                      <Link href={row.visitHref}>{row.typeLabel}</Link>
                    )}
                  </td>
                  <td className="py-2 pr-3">{row.reasonLabel}</td>
                  <td className="py-2 pr-3">{row.changeLabel}</td>
                  <td className="py-2 pr-3">{row.batchNumber}</td>
                  <td className="py-2 pr-3">{row.recordedBy}</td>
                  <td className="py-2">{row.whenLabel}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <Pagination
            page={history.page}
            pageSize={history.pageSize}
            total={history.total}
            hrefFor={(target) => inventoryItemHref(itemId, undefined, target)}
            label="Stock history pages"
          />
        </>
      ) : null}
    </section>
  );
}
