"""One clinic's categories, items, batches and append-only stock movements."""

from dataclasses import dataclass
from datetime import UTC, date, datetime
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from psycopg.errors import ForeignKeyViolation, UniqueViolation
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from dentacircle.domain.inventory import (
    BATCH_AUDIT_FIELDS,
    CATEGORY_AUDIT_FIELDS,
    ITEM_AUDIT_FIELDS,
    BatchStock,
    InventoryFieldError,
    changed_field_names,
    check_adjustment_reason,
    check_adjustment_sign,
    check_item_status,
    check_quantity_change,
    check_restock_quantity,
    check_rule_quantity,
    check_threshold,
    clean_batch_number,
    clean_category_name,
    clean_item_name,
    clean_unit,
    consumption_takes,
    expiry_problem,
    inventory_alerts,
    is_expired,
    is_expiring_soon,
)
from dentacircle.models.inventory_batch import InventoryBatch
from dentacircle.models.inventory_category import InventoryCategory
from dentacircle.models.inventory_item import InventoryItem
from dentacircle.models.inventory_transaction import InventoryTransaction
from dentacircle.models.procedure_resource_rule import ProcedureResourceRule
from dentacircle.repositories.appointment_type_repository import AppointmentTypeRepository
from dentacircle.repositories.inventory_repository import InventoryRepository
from dentacircle.repositories.user_repository import UserRepository
from dentacircle.services.audit_service import record
from dentacircle.services.clinic_day_service import clinic_zone


class DuplicateNameError(Exception):
    """The name is already used in this clinic, ignoring case."""


class DuplicateBatchError(Exception):
    """The batch number is already used on this item, ignoring case."""


class InventoryNotFoundError(Exception):
    """No such category, item or batch in the caller's clinic."""


class ItemInactiveError(Exception):
    """An inactive item cannot gain a batch or a restock. An adjustment is still allowed."""


class InsufficientStockError(Exception):
    """The movement would take the batch below zero. Nothing is written."""


class InvalidItemStatusError(Exception):
    """The item already has this status."""


@dataclass(frozen=True)
class CategoryView:
    id: UUID
    name: str
    item_count: int


@dataclass(frozen=True)
class CategoryLink:
    id: UUID
    name: str


@dataclass(frozen=True)
class ItemSummary:
    id: UUID
    name: str
    category: CategoryLink
    unit: str
    low_stock_threshold: int
    status: str
    batch_count: int
    stock: int


@dataclass(frozen=True)
class ItemView(ItemSummary):
    usable_stock: int
    alerts: tuple[str, ...]


@dataclass(frozen=True)
class BatchSummary:
    id: UUID
    batch_number: str
    expiry_on: date | None
    expired: bool
    quantity: int
    created_at: datetime


@dataclass(frozen=True)
class BatchView(BatchSummary):
    expiring_soon: bool


@dataclass(frozen=True)
class TransactionView:
    id: UUID
    type: str
    reason: str | None
    quantity_change: int
    batch_id: UUID
    batch_number: str
    recorded_by: str
    created_at: datetime
    appointment_id: UUID | None
    visit_on: date | None


@dataclass(frozen=True)
class ResourceRuleView:
    item_id: UUID
    item_name: str
    quantity: int


@dataclass(frozen=True)
class TransactionPage:
    items: list[TransactionView]
    total: int
    page: int
    page_size: int


@dataclass(frozen=True)
class ItemDetail:
    item: ItemView
    batches: list[BatchView]


@dataclass(frozen=True)
class ItemPage:
    items: list[ItemView]
    total: int
    page: int
    page_size: int


@dataclass(frozen=True)
class ItemChanges:
    fields: frozenset[str]
    name: str | None = None
    category_id: UUID | None = None
    unit: str | None = None
    low_stock_threshold: int | None = None


@dataclass(frozen=True)
class BatchChanges:
    fields: frozenset[str]
    batch_number: str | None = None
    expiry_on: date | None = None


def list_categories(session: Session, clinic_id: UUID) -> list[CategoryView]:
    rows = InventoryRepository(session, clinic_id).list_categories()
    return [CategoryView(category.id, category.name, count) for category, count in rows]


def create_category(
    session: Session, clinic_id: UUID, actor_user_id: UUID, name: str
) -> CategoryView:
    cleaned = clean_category_name(name)
    repository = InventoryRepository(session, clinic_id)
    if repository.find_category_by_name(cleaned) is not None:
        raise DuplicateNameError
    category = InventoryCategory(id=uuid4(), name=cleaned)
    repository.add_category(category)
    record(
        session,
        clinic_id,
        actor_user_id,
        "inventory_category",
        category.id,
        "create",
        changed_fields=[],
    )
    _flush(session, duplicate=DuplicateNameError)
    session.refresh(category)
    return CategoryView(category.id, category.name, 0)


def rename_category(
    session: Session, clinic_id: UUID, actor_user_id: UUID, category_id: UUID, name: str
) -> CategoryView:
    cleaned = clean_category_name(name)
    repository = InventoryRepository(session, clinic_id)
    category = repository.get_category(category_id, lock=True)
    if category is None:
        raise InventoryNotFoundError
    if cleaned == category.name:
        return _category_view(repository, category)
    taken = repository.find_category_by_name(cleaned)
    if taken is not None and taken.id != category.id:
        raise DuplicateNameError
    changed = changed_field_names({"name": category.name}, {"name": cleaned}, CATEGORY_AUDIT_FIELDS)
    category.name = cleaned
    if changed:
        record(
            session,
            clinic_id,
            actor_user_id,
            "inventory_category",
            category.id,
            "update",
            changed_fields=changed,
        )
    _flush(session, duplicate=DuplicateNameError)
    session.refresh(category)
    return _category_view(repository, category)


def list_items(
    session: Session,
    clinic_id: UUID,
    status: str,
    category_id: UUID | None,
    query: str | None,
    page: int,
    page_size: int,
    alert: str | None = None,
    now: datetime | None = None,
) -> ItemPage:
    today = _today(session, clinic_id, now or datetime.now(UTC))
    stored_status = None if status == "all" else status
    needle = None if query is None or query.strip() == "" else query.strip()
    rows, total = InventoryRepository(session, clinic_id).list_items(
        stored_status, category_id, needle, page, page_size, today, alert
    )
    return ItemPage(
        items=[
            _item_view(item, category, count, on_hand, usable, old, soon)
            for item, category, count, on_hand, usable, old, soon in rows
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


def get_item(session: Session, clinic_id: UUID, item_id: UUID, now: datetime) -> ItemDetail:
    repository = InventoryRepository(session, clinic_id)
    found = repository.get_item_with_category(item_id)
    if found is None:
        raise InventoryNotFoundError
    item, category = found
    zone = clinic_zone(session, clinic_id)
    today = now.astimezone(zone).date()
    quantities = repository.batch_quantities(item.id)
    batches = [
        _batch_view(batch, today, zone, quantities.get(batch.id, 0), item.status == "active")
        for batch in repository.list_batches(item.id)
    ]
    return ItemDetail(
        _item_view(
            item,
            category,
            len(batches),
            sum(batch.quantity for batch in batches),
            sum(batch.quantity for batch in batches if not batch.expired),
            any(batch.expired and batch.quantity > 0 for batch in batches),
            any(batch.expiring_soon for batch in batches),
        ),
        batches,
    )


def create_item(
    session: Session,
    clinic_id: UUID,
    actor_user_id: UUID,
    name: str,
    category_id: UUID,
    unit: str,
    low_stock_threshold: int,
) -> ItemSummary:
    cleaned_name = clean_item_name(name)
    cleaned_unit = clean_unit(unit)
    threshold = check_threshold(low_stock_threshold)
    repository = InventoryRepository(session, clinic_id)
    category = repository.get_category(category_id)
    if category is None:
        raise InventoryNotFoundError
    if repository.find_item_by_name(cleaned_name) is not None:
        raise DuplicateNameError
    item = InventoryItem(
        id=uuid4(),
        category_id=category.id,
        name=cleaned_name,
        unit=cleaned_unit,
        low_stock_threshold=threshold,
        status="active",
    )
    repository.add_item(item)
    record(
        session, clinic_id, actor_user_id, "inventory_item", item.id, "create", changed_fields=[]
    )
    _flush(session, duplicate=DuplicateNameError)
    session.refresh(item)
    return _item_summary(item, category, 0, 0)


def edit_item(
    session: Session,
    clinic_id: UUID,
    actor_user_id: UUID,
    item_id: UUID,
    changes: ItemChanges,
) -> ItemSummary:
    if not changes.fields:
        raise InventoryFieldError("body", "missing")
    cleaned_name = _required_name(changes)
    cleaned_unit = _required_unit(changes)
    threshold = _required_threshold(changes)
    if "category_id" in changes.fields and changes.category_id is None:
        raise InventoryFieldError("category_id", "missing")
    repository = InventoryRepository(session, clinic_id)
    item = repository.get_item(item_id, lock=True)
    if item is None:
        raise InventoryNotFoundError
    category = repository.get_category(item.category_id)
    if "category_id" in changes.fields:
        found = repository.get_category(changes.category_id) if changes.category_id else None
        if found is None:
            raise InventoryNotFoundError
        category = found
    if category is None:
        raise InventoryNotFoundError
    next_name = item.name if cleaned_name is None else cleaned_name
    taken = repository.find_item_by_name(next_name)
    if taken is not None and taken.id != item.id:
        raise DuplicateNameError
    after = {
        "name": next_name,
        "category_id": category.id,
        "unit": item.unit if cleaned_unit is None else cleaned_unit,
        "low_stock_threshold": item.low_stock_threshold if threshold is None else threshold,
    }
    before = {
        "name": item.name,
        "category_id": item.category_id,
        "unit": item.unit,
        "low_stock_threshold": item.low_stock_threshold,
    }
    changed = changed_field_names(before, after, ITEM_AUDIT_FIELDS)
    item.name = next_name
    item.category_id = category.id
    item.unit = item.unit if cleaned_unit is None else cleaned_unit
    if threshold is not None:
        item.low_stock_threshold = threshold
    if changed:
        record(
            session,
            clinic_id,
            actor_user_id,
            "inventory_item",
            item.id,
            "update",
            changed_fields=changed,
        )
    _flush(session, duplicate=DuplicateNameError)
    session.refresh(item)
    return _item_summary(
        item, category, repository.batch_count(item.id), repository.item_stock(item.id)
    )


def set_item_status(
    session: Session,
    clinic_id: UUID,
    actor_user_id: UUID,
    item_id: UUID,
    status: str,
) -> ItemSummary:
    checked = check_item_status(status)
    repository = InventoryRepository(session, clinic_id)
    item = repository.get_item(item_id, lock=True)
    if item is None:
        raise InventoryNotFoundError
    if item.status == checked:
        raise InvalidItemStatusError
    item.status = checked
    record(
        session,
        clinic_id,
        actor_user_id,
        "inventory_item",
        item.id,
        "status_change",
        changed_fields=["status"],
    )
    _flush(session, duplicate=DuplicateNameError)
    session.refresh(item)
    category = repository.category_for_item(item)
    if category is None:
        raise InventoryNotFoundError
    return _item_summary(
        item, category, repository.batch_count(item.id), repository.item_stock(item.id)
    )


def add_batch(
    session: Session,
    clinic_id: UUID,
    actor_user_id: UUID,
    item_id: UUID,
    batch_number: str,
    expiry_on: date | None,
    now: datetime,
) -> BatchSummary:
    cleaned = clean_batch_number(batch_number)
    zone = clinic_zone(session, clinic_id)
    _checked_expiry(expiry_on, zone, now)
    repository = InventoryRepository(session, clinic_id)
    item = repository.get_item(item_id, lock=True)
    if item is None:
        raise InventoryNotFoundError
    if item.status != "active":
        raise ItemInactiveError
    if repository.find_batch_by_number(item.id, cleaned) is not None:
        raise DuplicateBatchError
    batch = InventoryBatch(
        id=uuid4(),
        item_id=item.id,
        batch_number=cleaned,
        expiry_on=expiry_on,
    )
    repository.add_batch(batch)
    record(
        session,
        clinic_id,
        actor_user_id,
        "inventory_batch",
        batch.id,
        "create",
        changed_fields=[],
    )
    _flush(session, duplicate=DuplicateBatchError)
    session.refresh(batch)
    return _batch_summary(batch, now.astimezone(zone).date(), zone, 0)


def edit_batch(
    session: Session,
    clinic_id: UUID,
    actor_user_id: UUID,
    batch_id: UUID,
    changes: BatchChanges,
    now: datetime,
) -> BatchSummary:
    if not changes.fields:
        raise InventoryFieldError("body", "missing")
    zone = clinic_zone(session, clinic_id)
    cleaned = None
    if "batch_number" in changes.fields:
        if changes.batch_number is None:
            raise InventoryFieldError("batch_number", "missing")
        cleaned = clean_batch_number(changes.batch_number)
    if "expiry_on" in changes.fields:
        _checked_expiry(changes.expiry_on, zone, now)
    repository = InventoryRepository(session, clinic_id)
    batch = repository.get_batch(batch_id, lock=True)
    if batch is None:
        raise InventoryNotFoundError
    next_number = batch.batch_number if cleaned is None else cleaned
    taken = repository.find_batch_by_number(batch.item_id, next_number)
    if taken is not None and taken.id != batch.id:
        raise DuplicateBatchError
    next_expiry = batch.expiry_on if "expiry_on" not in changes.fields else changes.expiry_on
    changed = changed_field_names(
        {"batch_number": batch.batch_number, "expiry_on": batch.expiry_on},
        {"batch_number": next_number, "expiry_on": next_expiry},
        BATCH_AUDIT_FIELDS,
    )
    batch.batch_number = next_number
    batch.expiry_on = next_expiry
    if changed:
        record(
            session,
            clinic_id,
            actor_user_id,
            "inventory_batch",
            batch.id,
            "update",
            changed_fields=changed,
        )
    _flush(session, duplicate=DuplicateBatchError)
    session.refresh(batch)
    return _batch_summary(
        batch, now.astimezone(zone).date(), zone, repository.batch_quantity(batch.id)
    )


def restock(
    session: Session,
    clinic_id: UUID,
    actor_user_id: UUID,
    batch_id: UUID,
    quantity: int,
) -> TransactionView:
    """Add stock to one batch. An inactive item is refused. The batch row is locked."""
    checked = check_restock_quantity(quantity)
    repository = InventoryRepository(session, clinic_id)
    batch = repository.get_batch(batch_id, lock=True)
    if batch is None:
        raise InventoryNotFoundError
    item = repository.get_item(batch.item_id)
    if item is None:
        raise InventoryNotFoundError
    if item.status != "active":
        raise ItemInactiveError
    _refuse_negative_stock(repository, batch.id, checked)
    return _record_transaction(
        session,
        clinic_id,
        actor_user_id,
        repository,
        batch,
        "restock",
        None,
        checked,
    )


def adjust(
    session: Session,
    clinic_id: UUID,
    actor_user_id: UUID,
    batch_id: UUID,
    quantity_change: int,
    reason: str,
) -> TransactionView:
    """Write off or correct one batch. Allowed on an inactive item. The batch row is locked."""
    checked = check_quantity_change(quantity_change)
    checked_reason = check_adjustment_reason(reason)
    check_adjustment_sign(checked, checked_reason)
    repository = InventoryRepository(session, clinic_id)
    batch = repository.get_batch(batch_id, lock=True)
    if batch is None:
        raise InventoryNotFoundError
    _refuse_negative_stock(repository, batch.id, checked)
    return _record_transaction(
        session,
        clinic_id,
        actor_user_id,
        repository,
        batch,
        "adjustment",
        checked_reason,
        checked,
    )


def list_transactions(
    session: Session,
    clinic_id: UUID,
    item_id: UUID,
    page: int,
    page_size: int,
) -> TransactionPage:
    repository = InventoryRepository(session, clinic_id)
    if repository.get_item(item_id) is None:
        raise InventoryNotFoundError
    zone = clinic_zone(session, clinic_id)
    rows, total = repository.list_transactions(item_id, page, page_size)
    return TransactionPage(
        items=[
            _transaction_view(row, batch_number, recorded_by, zone, starts_at)
            for row, batch_number, recorded_by, starts_at in rows
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


def list_resource_rules(session: Session, clinic_id: UUID, type_id: UUID) -> list[ResourceRuleView]:
    if AppointmentTypeRepository(session, clinic_id).get(type_id) is None:
        raise InventoryNotFoundError
    rows = InventoryRepository(session, clinic_id).list_rules(type_id)
    return [ResourceRuleView(rule.item_id, name, rule.quantity) for rule, name in rows]


def set_resource_rule(
    session: Session,
    clinic_id: UUID,
    actor_user_id: UUID,
    type_id: UUID,
    item_id: UUID,
    quantity: int,
) -> ResourceRuleView:
    """Create or replace the one rule for this visit type and item."""
    checked = check_rule_quantity(quantity)
    if AppointmentTypeRepository(session, clinic_id).get(type_id) is None:
        raise InventoryNotFoundError
    repository = InventoryRepository(session, clinic_id)
    item = repository.get_item(item_id, lock=True)
    if item is None:
        raise InventoryNotFoundError
    if item.status != "active":
        raise ItemInactiveError
    existing = repository.get_rule(type_id, item_id)
    if existing is None:
        rule = ProcedureResourceRule(
            id=uuid4(),
            appointment_type_id=type_id,
            item_id=item.id,
            quantity=checked,
        )
        repository.add_rule(rule)
        record(
            session,
            clinic_id,
            actor_user_id,
            "procedure_resource_rule",
            rule.id,
            "create",
            changed_fields=[],
        )
    else:
        existing.quantity = checked
        existing.updated_at = datetime.now(UTC)
        record(
            session,
            clinic_id,
            actor_user_id,
            "procedure_resource_rule",
            existing.id,
            "update",
            changed_fields=["quantity"],
        )
    _flush(session)
    return ResourceRuleView(item.id, item.name, checked)


def remove_resource_rule(
    session: Session,
    clinic_id: UUID,
    actor_user_id: UUID,
    type_id: UUID,
    item_id: UUID,
) -> None:
    """Delete the rule. Past stock movements are left as they are."""
    if AppointmentTypeRepository(session, clinic_id).get(type_id) is None:
        raise InventoryNotFoundError
    repository = InventoryRepository(session, clinic_id)
    rule = repository.get_rule(type_id, item_id)
    if rule is None:
        raise InventoryNotFoundError
    record(
        session,
        clinic_id,
        actor_user_id,
        "procedure_resource_rule",
        rule.id,
        "delete",
        changed_fields=[],
    )
    repository.delete_rule(rule)
    _flush(session)


def consume_for_completed_visit(
    session: Session,
    clinic_id: UUID,
    actor_user_id: UUID,
    appointment_id: UUID,
    appointment_type_id: UUID,
    today: date,
) -> None:
    """Take stock for each active rule. Short stock takes what exists and does not fail.

    The visit row is already locked. Batches are locked in id order after that,
    so a concurrent adjustment cannot drive a batch below zero.
    """
    repository = InventoryRepository(session, clinic_id)
    active: list[ProcedureResourceRule] = []
    for rule, _name in repository.list_rules(appointment_type_id):
        item = repository.get_item(rule.item_id)
        if item is None or item.status != "active":
            continue
        active.append(rule)
    if not active:
        return
    locked = repository.lock_batches_for_items([rule.item_id for rule in active])
    # Read only now: the locks keep these totals true until the movements are written.
    quantities: dict[UUID, int] = {}
    for rule in active:
        quantities.update(repository.batch_quantities(rule.item_id))
    by_item: dict[UUID, list[BatchStock]] = {}
    for batch in locked:
        by_item.setdefault(batch.item_id, []).append(
            BatchStock(batch.id, batch.batch_number, batch.expiry_on, quantities.get(batch.id, 0))
        )
    for rule in active:
        takes = consumption_takes(by_item.get(rule.item_id, []), rule.quantity, today)
        for batch_id, amount in takes:
            _write_consumption(
                session,
                clinic_id,
                actor_user_id,
                repository,
                batch_id,
                appointment_id,
                -amount,
            )


def _record_transaction(
    session: Session,
    clinic_id: UUID,
    actor_user_id: UUID,
    repository: InventoryRepository,
    batch: InventoryBatch,
    type_name: str,
    reason: str | None,
    quantity_change: int,
) -> TransactionView:
    transaction = _add_movement(
        session,
        clinic_id,
        actor_user_id,
        repository,
        batch.id,
        type_name,
        quantity_change,
        reason=reason,
    )
    session.refresh(transaction)
    zone = clinic_zone(session, clinic_id)
    recorded_by = _actor_name(session, clinic_id, actor_user_id)
    return _transaction_view(transaction, batch.batch_number, recorded_by, zone, None)


def _write_consumption(
    session: Session,
    clinic_id: UUID,
    actor_user_id: UUID,
    repository: InventoryRepository,
    batch_id: UUID,
    appointment_id: UUID,
    quantity_change: int,
) -> None:
    _add_movement(
        session,
        clinic_id,
        actor_user_id,
        repository,
        batch_id,
        "consumption",
        quantity_change,
        appointment_id=appointment_id,
    )


def _add_movement(
    session: Session,
    clinic_id: UUID,
    actor_user_id: UUID,
    repository: InventoryRepository,
    batch_id: UUID,
    type_name: str,
    quantity_change: int,
    *,
    reason: str | None = None,
    appointment_id: UUID | None = None,
) -> InventoryTransaction:
    """Write one stock movement and its audit row."""
    transaction = InventoryTransaction(
        id=uuid4(),
        batch_id=batch_id,
        type=type_name,
        reason=reason,
        quantity_change=quantity_change,
        created_by_user_id=actor_user_id,
        appointment_id=appointment_id,
    )
    repository.add_transaction(transaction)
    record(
        session,
        clinic_id,
        actor_user_id,
        "inventory_transaction",
        transaction.id,
        "create",
        changed_fields=[],
    )
    _flush(session)
    return transaction


def _refuse_negative_stock(repository: InventoryRepository, batch_id: UUID, change: int) -> None:
    """Read the total while the caller holds the batch-row lock."""
    if repository.batch_quantity(batch_id) + change < 0:
        raise InsufficientStockError


def _actor_name(session: Session, clinic_id: UUID, actor_user_id: UUID) -> str:
    user = UserRepository(session, clinic_id).get(actor_user_id)
    if user is None:
        raise InventoryNotFoundError
    return user.full_name


def _required_name(changes: ItemChanges) -> str | None:
    if "name" not in changes.fields:
        return None
    if changes.name is None:
        raise InventoryFieldError("name", "missing")
    return clean_item_name(changes.name)


def _required_unit(changes: ItemChanges) -> str | None:
    if "unit" not in changes.fields:
        return None
    if changes.unit is None:
        raise InventoryFieldError("unit", "missing")
    return clean_unit(changes.unit)


def _required_threshold(changes: ItemChanges) -> int | None:
    if "low_stock_threshold" not in changes.fields:
        return None
    if changes.low_stock_threshold is None:
        raise InventoryFieldError("low_stock_threshold", "missing")
    return check_threshold(changes.low_stock_threshold)


def _checked_expiry(expiry_on: date | None, zone: ZoneInfo, now: datetime) -> None:
    if expiry_on is None:
        return
    problem = expiry_problem(expiry_on, zone, now)
    if problem is not None:
        raise InventoryFieldError("expiry_on", problem)


def _category_view(repository: InventoryRepository, category: InventoryCategory) -> CategoryView:
    return CategoryView(category.id, category.name, repository.count_items(category.id))


def _item_summary(
    item: InventoryItem, category: InventoryCategory, batch_count: int, stock: int
) -> ItemSummary:
    return ItemSummary(
        id=item.id,
        name=item.name,
        category=CategoryLink(category.id, category.name),
        unit=item.unit,
        low_stock_threshold=item.low_stock_threshold,
        status=item.status,
        batch_count=batch_count,
        stock=stock,
    )


def _item_view(
    item: InventoryItem,
    category: InventoryCategory,
    batch_count: int,
    stock: int,
    usable: int,
    expired: bool,
    soon: bool,
) -> ItemView:
    return ItemView(
        id=item.id,
        name=item.name,
        category=CategoryLink(category.id, category.name),
        unit=item.unit,
        low_stock_threshold=item.low_stock_threshold,
        status=item.status,
        batch_count=batch_count,
        stock=stock,
        usable_stock=usable,
        alerts=tuple(
            inventory_alerts(
                item.status == "active", usable, item.low_stock_threshold, expired, soon
            )
        ),
    )


def _batch_summary(
    batch: InventoryBatch, today: date, zone: ZoneInfo, quantity: int
) -> BatchSummary:
    return BatchSummary(
        id=batch.id,
        batch_number=batch.batch_number,
        expiry_on=batch.expiry_on,
        expired=is_expired(batch.expiry_on, today),
        quantity=quantity,
        created_at=batch.created_at.astimezone(zone),
    )


def _batch_view(
    batch: InventoryBatch, today: date, zone: ZoneInfo, quantity: int, active: bool
) -> BatchView:
    return BatchView(
        id=batch.id,
        batch_number=batch.batch_number,
        expiry_on=batch.expiry_on,
        expired=is_expired(batch.expiry_on, today),
        quantity=quantity,
        created_at=batch.created_at.astimezone(zone),
        expiring_soon=active and is_expiring_soon(batch.expiry_on, quantity, today),
    )


def _transaction_view(
    transaction: InventoryTransaction,
    batch_number: str,
    recorded_by: str,
    zone: ZoneInfo,
    starts_at: datetime | None,
) -> TransactionView:
    visit_on = None if starts_at is None else starts_at.astimezone(zone).date()
    return TransactionView(
        id=transaction.id,
        type=transaction.type,
        reason=transaction.reason,
        quantity_change=transaction.quantity_change,
        batch_id=transaction.batch_id,
        batch_number=batch_number,
        recorded_by=recorded_by,
        created_at=transaction.created_at.astimezone(zone),
        appointment_id=transaction.appointment_id,
        visit_on=visit_on,
    )


def _today(session: Session, clinic_id: UUID, now: datetime) -> date:
    return now.astimezone(clinic_zone(session, clinic_id)).date()


def _flush(session: Session, *, duplicate: type[Exception] | None = None) -> None:
    """Pass `duplicate` when a repeated name or number is possible. Without it, one is a bug."""
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        if duplicate is not None and isinstance(exc.orig, UniqueViolation):
            raise duplicate from None
        if isinstance(exc.orig, ForeignKeyViolation):
            raise InventoryNotFoundError from None
        raise
