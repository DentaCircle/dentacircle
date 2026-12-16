"""Audit actions and record types. The database check constraint lists the same actions."""

AUDIT_ACTIONS = ("create", "update", "status_change", "delete")

# Every entity_type that audit_service.record is called with today. A test checks each call.
AUDIT_ENTITY_TYPES = (
    "patient",
    "appointment",
    "care_plan",
    "care_item",
    "care_session",
    "follow_up",
    "recall",
    "document",
    "lab_work",
    "inventory_item",
    "inventory_category",
    "inventory_batch",
    "inventory_transaction",
    "procedure_resource_rule",
    "reminder",
    "message",
    "messaging_contact",
)

AUDIT_PAGE_SIZE = 50
AUDIT_DEFAULT_DAYS = 7
