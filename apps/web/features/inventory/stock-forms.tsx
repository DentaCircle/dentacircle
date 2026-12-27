"use client";

import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { inventoryItemHref } from "@/features/inventory/links";
import {
  CHOOSE_A_REASON,
  ENTER_A_CHANGE,
  ENTER_A_QUANTITY,
  NEGATIVE_CHANGE,
  inventoryFailure,
} from "@/features/inventory/notices";
import { SaveForm } from "@/features/inventory/save-form";
import { adjustInventoryBatch, restockInventoryBatch } from "@/lib/api/client";

const REASONS = [
  { value: "damaged", label: "Damaged" },
  { value: "expired", label: "Expired" },
  { value: "correction", label: "Correction" },
] as const;

export function AddStockForm({ itemId, batchId }: { itemId: string; batchId: string }) {
  return (
    <SaveForm
      idPrefix={`restock-${batchId}`}
      button="Add stock"
      fields={
        <QuantityField id={`restock-${batchId}-quantity`} label="Quantity" name="quantity" />
      }
      validate={(data) => {
        const quantity = String(data.get("quantity") ?? "").trim();
        if (!/^(?:[1-9]\d*)$/.test(quantity) || Number(quantity) > 1_000_000) {
          return { quantity: ENTER_A_QUANTITY };
        }
        return null;
      }}
      onSave={async (data) => {
        const quantity = String(data.get("quantity") ?? "").trim();
        const result = await restockInventoryBatch(batchId, quantity);
        if (!result.ok) return inventoryFailure(result.error);
        return "saved";
      }}
      afterSave={inventoryItemHref(itemId, "stock-added")}
    />
  );
}

export function AdjustForm({ itemId, batchId }: { itemId: string; batchId: string }) {
  return (
    <SaveForm
      idPrefix={`adjust-${batchId}`}
      button="Adjust"
      fields={
        <>
          <QuantityField
            id={`adjust-${batchId}-change`}
            label="Quantity change"
            name="quantity_change"
          />
          <div className="flex flex-col gap-1">
            <Label htmlFor={`adjust-${batchId}-reason`}>Reason</Label>
            <select
              id={`adjust-${batchId}-reason`}
              name="reason"
              defaultValue=""
              className="h-9 rounded-md border bg-background px-2 text-sm"
            >
              <option value="">Choose a reason</option>
              {REASONS.map((reason) => (
                <option key={reason.value} value={reason.value}>
                  {reason.label}
                </option>
              ))}
            </select>
          </div>
        </>
      }
      validate={(data) => {
        const change = String(data.get("quantity_change") ?? "").trim();
        const reason = String(data.get("reason") ?? "");
        const errors: Record<string, string> = {};
        if (!/^-?(?:[1-9]\d*)$/.test(change) || Number(change.replace("-", "")) > 1_000_000) {
          errors.quantity_change = ENTER_A_CHANGE;
        }
        if (reason !== "damaged" && reason !== "expired" && reason !== "correction") {
          errors.reason = CHOOSE_A_REASON;
        } else if (
          (reason === "damaged" || reason === "expired") &&
          errors.quantity_change === undefined &&
          !change.startsWith("-")
        ) {
          errors.quantity_change = NEGATIVE_CHANGE;
        }
        return Object.keys(errors).length === 0 ? null : errors;
      }}
      onSave={async (data) => {
        const result = await adjustInventoryBatch(
          batchId,
          String(data.get("quantity_change") ?? "").trim(),
          String(data.get("reason") ?? ""),
        );
        if (!result.ok) return inventoryFailure(result.error);
        return "saved";
      }}
      afterSave={inventoryItemHref(itemId, "stock-adjusted")}
    />
  );
}

function QuantityField({ id, label, name }: { id: string; label: string; name: string }) {
  return (
    <div className="flex flex-col gap-1">
      <Label htmlFor={id}>{label}</Label>
      <Input id={id} name={name} inputMode="numeric" className="w-36" />
    </div>
  );
}
