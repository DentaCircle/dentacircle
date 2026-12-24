"use client";

import { useRef, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { fieldErrors, type PatientField } from "@/features/patients/field-errors";
import { parseErrorBody } from "@/lib/api/errors";
import { fetchWithTimeout } from "@/lib/api/transport";

const PATIENT_ID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const UNCERTAIN_SAVE = "We could not confirm the save. Check the patient list before retrying.";

export type PatientFormValues = {
  fullName: string;
  phone: string;
  dateOfBirth: string;
};

const EMPTY_VALUES: PatientFormValues = { fullName: "", phone: "", dateOfBirth: "" };

type PatientFormProps = {
  mode: "create" | "edit";
  patientId?: string;
  initial?: PatientFormValues;
};

export function PatientForm({ mode, patientId, initial = EMPTY_VALUES }: PatientFormProps) {
  const router = useRouter();
  const isSubmittingRef = useRef(false);
  const [fullName, setFullName] = useState(initial.fullName);
  const [phone, setPhone] = useState(initial.phone);
  const [dateOfBirth, setDateOfBirth] = useState(initial.dateOfBirth);
  const [fieldMessage, setFieldMessage] = useState<Partial<Record<PatientField, string>>>({});
  const [formMessage, setFormMessage] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (isSubmittingRef.current) return;
    isSubmittingRef.current = true;
    setIsSubmitting(true);
    setFieldMessage({});
    setFormMessage(null);

    const request =
      mode === "create"
        ? createRequest(fullName, phone, dateOfBirth)
        : editRequest(patientId, fullName, phone, dateOfBirth);
    if (request === null) {
      setFormMessage("The patient could not be saved.");
      isSubmittingRef.current = false;
      setIsSubmitting(false);
      return;
    }

    try {
      const response = await fetchWithTimeout(request.path, {
        method: request.method,
        headers: { "content-type": "application/json" },
        credentials: "same-origin",
        body: JSON.stringify(request.body),
      });
      if (response.ok) {
        if (mode === "create") {
          const savedId = readPatientId(await readJson(response));
          if (savedId === null) {
            setFormMessage(UNCERTAIN_SAVE);
          } else {
            router.push(`/patients/${savedId}?saved=1`);
            router.refresh();
            return;
          }
        } else if (patientId !== undefined) {
          router.push(`/patients/${patientId}?saved=1`);
          router.refresh();
          return;
        }
      } else {
        const error = parseErrorBody(response.status, await readJson(response));
        if (error.kind === "api" && error.status === 422) {
          const fields = fieldErrors(error.message);
          if (Object.keys(fields).length === 0) {
            setFormMessage("The patient could not be saved.");
          } else {
            setFieldMessage(fields);
          }
        } else if (error.kind === "api" && error.status === 403) {
          setFormMessage("You do not have access.");
        } else {
          setFormMessage(mode === "create" && response.status >= 500 ? UNCERTAIN_SAVE : "The patient could not be saved.");
        }
      }
    } catch {
      setFormMessage(mode === "create" ? UNCERTAIN_SAVE : "Could not reach the server.");
    }

    isSubmittingRef.current = false;
    setIsSubmitting(false);
  }

  return (
    <form className="flex flex-col gap-4" onSubmit={onSubmit}>
      <Field
        id="full_name"
        label="Name"
        value={fullName}
        message={fieldMessage.full_name}
        onChange={setFullName}
        autoComplete="name"
      />
      <Field
        id="phone"
        label="Phone"
        value={phone}
        message={fieldMessage.phone}
        onChange={setPhone}
        autoComplete="tel"
      />
      <Field
        id="date_of_birth"
        label="Date of birth (optional)"
        value={dateOfBirth}
        message={fieldMessage.date_of_birth}
        onChange={setDateOfBirth}
        type="date"
      />
      {formMessage === null ? null : (
        <p role="alert" className="text-sm text-destructive">
          {formMessage}
        </p>
      )}
      <Button type="submit" disabled={isSubmitting}>
        Save patient
      </Button>
    </form>
  );
}

function createRequest(fullName: string, phone: string, dateOfBirth: string): PatientRequest {
  const body: { full_name: string; phone: string; date_of_birth?: string } = { full_name: fullName, phone };
  if (dateOfBirth !== "") body.date_of_birth = dateOfBirth;
  return { method: "POST", path: "/api/patients", body };
}

function editRequest(
  patientId: string | undefined,
  fullName: string,
  phone: string,
  dateOfBirth: string,
): PatientRequest | null {
  if (patientId === undefined) return null;
  return {
    method: "PATCH",
    path: `/api/patients/${patientId}`,
    body: {
      full_name: fullName,
      phone,
      date_of_birth: dateOfBirth === "" ? null : dateOfBirth,
    },
  };
}

type PatientRequest = {
  method: "POST" | "PATCH";
  path: string;
  body: { full_name: string; phone: string; date_of_birth?: string | null };
};

function Field({
  id,
  label,
  value,
  message,
  onChange,
  type = "text",
  autoComplete,
}: {
  id: string;
  label: string;
  value: string;
  message: string | undefined;
  onChange: (value: string) => void;
  type?: string;
  autoComplete?: string;
}) {
  const messageId = `${id}-error`;
  return (
    <div className="flex flex-col gap-2">
      <Label htmlFor={id}>{label}</Label>
      <Input
        id={id}
        name={id}
        type={type}
        autoComplete={autoComplete}
        value={value}
        aria-invalid={message !== undefined}
        aria-describedby={message === undefined ? undefined : messageId}
        onChange={(event) => onChange(event.target.value)}
      />
      {message === undefined ? null : (
        <p id={messageId} role="alert" className="text-sm text-destructive">
          {message}
        </p>
      )}
    </div>
  );
}

async function readJson(response: Response): Promise<unknown> {
  try {
    return await response.json();
  } catch {
    return null;
  }
}

function readPatientId(payload: unknown): string | null {
  if (typeof payload !== "object" || payload === null || !("id" in payload)) return null;
  const id = payload.id;
  if (typeof id !== "string" || !PATIENT_ID.test(id)) return null;
  return id;
}
