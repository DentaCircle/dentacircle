"""Small pieces several route modules share. It imports no route module."""

import re
from datetime import date, datetime
from typing import Annotated

from fastapi.exceptions import RequestValidationError
from pydantic import AfterValidator, BaseModel, BeforeValidator
from pydantic_core import PydanticCustomError

from dentacircle.services.patient_service import MAX_PAGE_SIZE

# OFFSET is a PostgreSQL bigint. Cap page so (page - 1) * page_size stays in range
# even when page_size is the maximum.
MAX_PAGE = (2**63 - 1) // MAX_PAGE_SIZE + 1


# The two class names are also the OpenAPI component names, so renaming one changes the contract.
class ErrorBody(BaseModel):
    code: str
    message: str
    request_id: str


class ErrorResponse(BaseModel):
    error: ErrorBody


def body_field_error(field: str, code: str) -> RequestValidationError:
    """A 422 for one body field. It carries the rule's code and never the submitted value."""
    return RequestValidationError(
        [{"type": code, "loc": ("body", field), "msg": code, "input": None}]
    )


def trimmed(value: object) -> object:
    if isinstance(value, str):
        return value.strip()
    return value


def _iso_date(value: object) -> object:
    if isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value) is None:
        raise ValueError("invalid_date")
    return value


def _require_offset(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise PydanticCustomError("timezone_naive", "invalid")
    return value


IsoDate = Annotated[date, BeforeValidator(_iso_date)]
OffsetDatetime = Annotated[datetime, AfterValidator(_require_offset)]
