"use client";

import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { FieldMessages } from "@/features/inventory/notices";
import { SaveForm } from "@/features/inventory/save-form";
import type { ApiError } from "@/lib/api/errors";
import { removeResourceRule, saveResourceRule } from "@/lib/api/client";

export const ENTER_A_RULE_QUANTITY = "Enter a whole number from 1 to 1,000.";
export const RULE_NOT_FOUND = "Not found.";
export const RULE_INACTIVE = "This item is inactive.";

export type RuleItemOption = { id: string; name: string };

export function AddRuleForm({
  typeId,
  typeName,
  items,
}: {
  typeId: string;
  typeName: string;
  items: RuleItemOption[];
}) {
  return (
    <SaveForm
      label={`Add a rule for ${typeName}`}
      button="Add rule"
      afterSave="/inventory/rules?notice=rule-saved"
      fields={
        <>
          <div className="flex flex-col gap-1">
            <Label htmlFor={`add-${typeId}-item`}>Item</Label>
            <select
              id={`add-${typeId}-item`}
              name="item_id"
              defaultValue=""
              className="h-9 rounded-md border bg-background px-2 text-sm"
            >
              <option value="">Choose an item</option>
              {items.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.name}
                </option>
              ))}
            </select>
          </div>
          <QuantityField id={`add-${typeId}-quantity`} />
        </>
      }
      validate={(data) => {
        const fields: Record<string, string> = {};
        if (String(data.get("item_id") ?? "") === "") fields.item_id = "Choose an item.";
        const quantity = ruleQuantityError(String(data.get("quantity") ?? "").trim());
        if (quantity !== null) fields.quantity = quantity;
        return Object.keys(fields).length === 0 ? null : fields;
      }}
      onSave={async (data) => {
        const result = await saveResourceRule(
          typeId,
          String(data.get("item_id") ?? ""),
          String(data.get("quantity") ?? "").trim(),
        );
        if (!result.ok) return ruleFailure(result.error);
        return "saved";
      }}
    />
  );
}

export function ChangeRuleForm({
  typeId,
  itemId,
  itemName,
  quantity,
}: {
  typeId: string;
  itemId: string;
  itemName: string;
  quantity: number;
}) {
  return (
    <SaveForm
      label={`Change ${itemName}`}
      button="Save"
      afterSave="/inventory/rules?notice=rule-saved"
      fields={<QuantityField id={`change-${typeId}-${itemId}`} defaultValue={String(quantity)} />}
      validate={(data) => {
        const message = ruleQuantityError(String(data.get("quantity") ?? "").trim());
        return message === null ? null : { quantity: message };
      }}
      onSave={async (data) => {
        const result = await saveResourceRule(
          typeId,
          itemId,
          String(data.get("quantity") ?? "").trim(),
        );
        if (!result.ok) return ruleFailure(result.error);
        return "saved";
      }}
    />
  );
}

export function RemoveRuleForm({
  typeId,
  itemId,
  itemName,
}: {
  typeId: string;
  itemId: string;
  itemName: string;
}) {
  return (
    <SaveForm
      label={`Remove ${itemName}`}
      button="Remove"
      afterSave="/inventory/rules?notice=rule-removed"
      fields={null}
      validate={() => null}
      onSave={async () => {
        const result = await removeResourceRule(typeId, itemId);
        if (!result.ok) return ruleFailure(result.error);
        return "saved";
      }}
    />
  );
}

function QuantityField({ id, defaultValue }: { id: string; defaultValue?: string }) {
  return (
    <div className="flex flex-col gap-1">
      <Label htmlFor={id}>Quantity</Label>
      <Input
        id={id}
        name="quantity"
        inputMode="numeric"
        defaultValue={defaultValue}
        className="w-28"
      />
    </div>
  );
}

function ruleQuantityError(value: string): string | null {
  if (!/^[1-9]\d*$/.test(value)) return ENTER_A_RULE_QUANTITY;
  if (Number(value) > 1000) return ENTER_A_RULE_QUANTITY;
  return null;
}

function ruleFailure(error: ApiError): FieldMessages {
  if (error.kind === "timeout") return { form: "The change took too long. Try again.", fields: {} };
  if (error.kind === "network") {
    return { form: "The change could not reach the server. Try again.", fields: {} };
  }
  if (error.status === 404) return { form: RULE_NOT_FOUND, fields: {} };
  if (error.status === 409) return { form: RULE_INACTIVE, fields: {} };
  if (error.status === 403) return { form: "You do not have access.", fields: {} };
  if (error.status === 422 && error.message.includes("quantity")) {
    return { form: null, fields: { quantity: ENTER_A_RULE_QUANTITY } };
  }
  if (error.status === 422) return { form: "Check the form.", fields: {} };
  return { form: "Something went wrong.", fields: {} };
}
