import { validationErrors } from "@/lib/api/errors";

const FIELD_TEXT: Record<string, string> = {
  "full_name:string_too_short": "Enter a name.",
  "full_name:string_too_long": "Use 200 characters or fewer.",
  "phone:string_too_short": "Enter a phone number.",
  "phone:string_too_long": "Use 30 characters or fewer.",
  "phone:phone_digits": "Enter 7 to 15 digits.",
  "date_of_birth:date_future": "Date of birth cannot be in the future.",
  "date_of_birth:date_before_min": "Date of birth cannot be before 1900.",
};

const FIELDS = ["full_name", "phone", "date_of_birth"] as const;

export type PatientField = (typeof FIELDS)[number];

export function fieldErrors(message: string): Partial<Record<PatientField, string>> {
  const errors: Partial<Record<PatientField, string>> = {};
  for (const { location, code } of validationErrors(message)) {
    const field = FIELDS.find((name) => location === `body.${name}`);
    if (field === undefined) continue;
    errors[field] = FIELD_TEXT[`${field}:${code}`] ?? "Check this field.";
  }
  return errors;
}
