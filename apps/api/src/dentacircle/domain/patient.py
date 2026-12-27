"""Patient field rules, display ids, and how a search box is read.

Search is plain "contains". There is no trigram index.

`q` is one of these, after trimming:

- Blank: no filter.
- A patient id: `P-0012`, `p0012`, `p-12`, or a bare number of 1 to 4 digits (`12`,
  `0012`). These match that patient number exactly. `P-10000` is still an id.
- A phone: 5 or more digits, or digits mixed with spaces, `+`, `-`, `(` and `)`.
  Matching uses the digits only, and "contains". `98765` is a phone, not patient 98765.
  A bare 5-digit-or-longer number is a phone so a short id search does not also match
  most phone numbers. `10000` is a phone; use `P-10000` for that id.
- A name: any other text. Each whitespace-separated word must appear in the name,
  ignoring case. A word may appear in any order. `%` is a literal character.

Ids and phones may be typed in the digits of any script. They are read as 0-9.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from typing import Literal

from dentacircle.domain.field_error import FieldError

MAX_NAME_LENGTH = 200
MAX_PHONE_LENGTH = 30
MIN_PHONE_DIGITS = 7
MAX_PHONE_DIGITS = 15
MIN_DATE_OF_BIRTH = date(1900, 1, 1)
# Display ids are padded to 4 digits, so a bare number that long is an id.
# Longer bare numbers are phone fragments. See the module docstring.
_BARE_ID_MAX_DIGITS = 4
_PHONE_CHARS = set("0123456789+-() ")
# patient_number is a PostgreSQL integer. A larger id search must not reach the query.
_MAX_PATIENT_NUMBER = 2_147_483_647

PATIENT_ROLES = ("receptionist", "clinician", "clinic_admin")
PATIENT_STATUSES = ("active", "inactive")
# Names an audit row may list. Values never go in the row.
PATIENT_AUDIT_FIELDS = ("full_name", "phone", "date_of_birth", "status")


class PatientFieldError(FieldError):
    """One field failed a rule. `code` is a validation name and carries no submitted value."""


@dataclass(frozen=True)
class SearchFilter:
    mode: Literal["all", "none", "name", "phone", "number"]
    name_words: tuple[str, ...] = ()
    name_words_lower: tuple[str, ...] = ()
    phone_digits: str = ""
    phone_digits_typed: str = ""
    patient_number: int | None = None


def display_id(patient_number: int) -> str:
    return f"P-{patient_number:04d}"


def changed_field_names(before: Mapping[str, object], after: Mapping[str, object]) -> list[str]:
    """Field names whose values differ. Order follows PATIENT_AUDIT_FIELDS.

    A name that is missing on either side is left out. Names outside
    PATIENT_AUDIT_FIELDS are ignored, so phone_digits cannot be recorded.
    """
    changed: list[str] = []
    for field in PATIENT_AUDIT_FIELDS:
        if field not in before or field not in after:
            continue
        if before[field] != after[field]:
            changed.append(field)
    return changed


def check_status(status: str) -> str:
    if status not in PATIENT_STATUSES:
        raise PatientFieldError("status", "literal_error")
    return status


def clean_name(name: str) -> str:
    trimmed = name.strip()
    if not trimmed:
        raise PatientFieldError("full_name", "string_too_short")
    if len(trimmed) > MAX_NAME_LENGTH:
        raise PatientFieldError("full_name", "string_too_long")
    return trimmed


def clean_phone(phone: str) -> tuple[str, str]:
    """Return the trimmed phone with its punctuation, and its digits.

    Digits of another script become 0-9 in both, so a search finds them.
    A leading `+` is kept in the stored phone and dropped from the digits.
    Spaces, `-`, `(` and `)` are kept in the stored phone and dropped from the digits.
    """
    trimmed = _ascii_digits(phone.strip())
    if not trimmed:
        raise PatientFieldError("phone", "string_too_short")
    if len(trimmed) > MAX_PHONE_LENGTH:
        raise PatientFieldError("phone", "string_too_long")
    body = trimmed[1:] if trimmed.startswith("+") else trimmed
    digits: list[str] = []
    for char in body:
        if char.isdecimal():
            digits.append(char)
            continue
        if char in " -()":
            continue
        raise PatientFieldError("phone", "phone_digits")
    phone_digits = "".join(digits)
    if len(phone_digits) < MIN_PHONE_DIGITS or len(phone_digits) > MAX_PHONE_DIGITS:
        raise PatientFieldError("phone", "phone_digits")
    return trimmed, phone_digits


def check_date_of_birth(value: date | None, today: date) -> None:
    """`today` is the clinic's local date. A missing date is allowed."""
    if value is None:
        return
    if value < MIN_DATE_OF_BIRTH:
        raise PatientFieldError("date_of_birth", "date_before_min")
    if value > today:
        raise PatientFieldError("date_of_birth", "date_future")


def parse_search(raw: str | None) -> SearchFilter:
    if raw is None or raw.strip() == "":
        return SearchFilter("all")
    trimmed = raw.strip()
    number_text = _ascii_digits(trimmed)
    prefixed = _prefixed_id(number_text)
    if prefixed is not None:
        return SearchFilter("number", patient_number=prefixed)
    # isdecimal, not isdigit: isdigit also accepts characters such as "²" that int() refuses.
    if number_text.isdecimal():
        if len(number_text) <= _BARE_ID_MAX_DIGITS:
            return SearchFilter("number", patient_number=int(number_text))
        return _phone_filter(trimmed)
    if _is_phone_text(number_text):
        return _phone_filter(trimmed)
    words = trimmed.split()
    if not words:
        return SearchFilter("none")
    return SearchFilter(
        "name",
        name_words=tuple(word.casefold() for word in words),
        name_words_lower=tuple(word.lower() for word in words),
    )


def _phone_filter(typed: str) -> SearchFilter:
    digits = "".join(char for char in typed if char.isdecimal())
    return SearchFilter("phone", phone_digits=_ascii_digits(digits), phone_digits_typed=digits)


def _ascii_digits(text: str) -> str:
    """Write the decimal digits of any script as 0-9. Other characters stay."""
    return "".join(str(int(char)) if char.isdecimal() else char for char in text)


def _prefixed_id(trimmed: str) -> int | None:
    if not trimmed or trimmed[0] not in "Pp":
        return None
    rest = trimmed[1:]
    if rest.startswith("-"):
        rest = rest[1:]
    if not rest.isdecimal():
        return None
    number = int(rest)
    if number > _MAX_PATIENT_NUMBER:
        return None
    return number


def _is_phone_text(trimmed: str) -> bool:
    if not any(char.isdigit() for char in trimmed):
        return False
    return all(char in _PHONE_CHARS for char in trimmed)
