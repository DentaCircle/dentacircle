"use client";

import { useRef, useState, type FormEvent, type ReactNode } from "react";
import { useRouter } from "next/navigation";

import { Button } from "@/components/ui/button";
import { UNREACHABLE_MESSAGE } from "@/lib/api/errors";
import type { FieldMessages } from "@/features/inventory/notices";

type SaveFormProps = {
  label?: string;
  idPrefix?: string;
  button: string;
  fields: ReactNode;
  validate: (data: FormData) => Record<string, string> | null;
  onSave: (data: FormData) => Promise<"saved" | FieldMessages>;
  afterSave: string;
};

/** A small inline form: checks the fields, saves once, then goes to `afterSave`. */
export function SaveForm({
  label,
  idPrefix,
  button,
  fields,
  validate,
  onSave,
  afterSave,
}: SaveFormProps) {
  const router = useRouter();
  const isSubmittingRef = useRef(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [formMessage, setFormMessage] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (isSubmittingRef.current) return;
    const form = event.currentTarget;
    const data = new FormData(form);
    const local = validate(data);
    if (local !== null) {
      setFieldErrors(local);
      setFormMessage(null);
      return;
    }
    isSubmittingRef.current = true;
    setIsSubmitting(true);
    setFormMessage(null);
    setFieldErrors({});
    try {
      const result = await onSave(data);
      if (result !== "saved") {
        setFormMessage(result.form);
        setFieldErrors(result.fields);
        return;
      }
      form.reset();
      router.push(afterSave);
      router.refresh();
    } catch {
      setFormMessage(UNREACHABLE_MESSAGE);
    } finally {
      isSubmittingRef.current = false;
      setIsSubmitting(false);
    }
  }

  return (
    <form
      onSubmit={onSubmit}
      aria-label={label}
      className="flex flex-wrap items-end gap-2"
      data-form={idPrefix}
    >
      {fields}
      <Button type="submit" disabled={isSubmitting}>
        {button}
      </Button>
      {Object.values(fieldErrors).map((message) => (
        <p key={message} role="alert" className="text-sm text-destructive">
          {message}
        </p>
      ))}
      {formMessage === null ? null : (
        <p role="alert" className="text-sm text-destructive">
          {formMessage}
        </p>
      )}
    </form>
  );
}
