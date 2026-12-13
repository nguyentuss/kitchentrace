"""The write services. Each method that writes runs in one transaction and records its actor."""

from collections.abc import Sequence
from dataclasses import asdict, dataclass
from datetime import datetime
from decimal import Decimal

from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from kitchentrace.accounts.models import User
from kitchentrace.kitchen.errors import (
    BatchNotServable,
    EmptyLink,
    HoldNotActive,
    HoldStillActive,
    IncidentNotOpen,
    LotNotUsable,
)
from kitchentrace.kitchen.models import (
    Batch,
    Delivery,
    Hold,
    HoldOutcome,
    Incident,
    Location,
    Lot,
    Serving,
    Supplier,
)


@dataclass(frozen=True)
class LotInput:
    product: str
    quantity: Decimal
    unit: str
    supplier_lot_code: str = ""


def _require_links(links: Sequence[object], what: str) -> None:
    if not links:
        raise EmptyLink(f"Cần ít nhất một {what}.")


class CaptureService:
    def __init__(self, actor: User) -> None:
        self.actor = actor

    @transaction.atomic
    def record_delivery(
        self,
        supplier: Supplier,
        received_at: datetime,
        lots: Sequence[LotInput],
        invoice_ref: str = "",
    ) -> Delivery:
        _require_links(lots, "lô hàng")
        delivery = Delivery.objects.create(
            supplier=supplier,
            received_at=received_at,
            invoice_ref=invoice_ref,
            recorded_by=self.actor,
        )
        Lot.objects.bulk_create(Lot(delivery=delivery, **asdict(lot)) for lot in lots)
        return delivery

    @transaction.atomic
    def record_batch(self, dish: str, prepared_at: datetime, lots: Sequence[Lot]) -> Batch:
        _require_links(lots, "lô hàng")
        ids = {lot.pk for lot in lots}
        _lock_lots(Lot.objects.filter(pk__in=ids))
        if Lot.objects.filter(pk__in=ids).available().count() != len(ids):
            raise LotNotUsable("Có lô đang bị giữ hoặc đã hủy.")
        batch = Batch.objects.create(dish=dish, prepared_at=prepared_at, recorded_by=self.actor)
        batch.lots.set(ids)
        return batch

    @transaction.atomic
    def record_serving(
        self, location: Location, served_at: datetime, headcount: int, batches: Sequence[Batch]
    ) -> Serving:
        _require_links(batches, "mẻ nấu")
        ids = {batch.pk for batch in batches}
        _lock_lots(Lot.objects.filter(batches__in=ids))
        if Batch.objects.filter(pk__in=ids).servable().count() != len(ids):
            raise BatchNotServable("Có mẻ nấu dùng lô đang bị giữ hoặc đã hủy.")
        serving = Serving.objects.create(
            location=location, served_at=served_at, headcount=headcount, recorded_by=self.actor
        )
        serving.batches.set(ids)
        return serving


class IncidentService:
    def __init__(self, actor: User) -> None:
        self.actor = actor

    @transaction.atomic
    def report(self, title: str, description: str, serving: Serving | None = None) -> Incident:
        return Incident.objects.create(
            title=title,
            description=description,
            serving=serving,
            reported_by=self.actor,
            reported_at=timezone.now(),
        )

    @transaction.atomic
    def hold(self, incident: Incident, lot: Lot) -> Hold:
        _require_open(incident)
        _lock_lots(Lot.objects.filter(pk=lot.pk))
        if not Lot.objects.filter(pk=lot.pk).available().exists():
            raise LotNotUsable("Lô này đang bị giữ hoặc đã hủy.")
        return Hold.objects.create(
            incident=incident, lot=lot, placed_by=self.actor, placed_at=timezone.now()
        )

    @transaction.atomic
    def end_hold(self, hold: Hold, outcome: HoldOutcome) -> Hold:
        hold = Hold.objects.select_for_update().get(pk=hold.pk)
        if hold.ended_at is not None:
            raise HoldNotActive("Lệnh giữ này đã kết thúc.")
        hold.outcome = outcome
        hold.ended_by = self.actor
        hold.ended_at = timezone.now()
        hold.save()
        return hold

    @transaction.atomic
    def close(self, incident: Incident, conclusion: str) -> Incident:
        incident = _require_open(incident)
        if incident.holds.filter(ended_at__isnull=True).exists():
            raise HoldStillActive("Hãy kết thúc mọi lệnh giữ trước khi đóng sự cố.")
        incident.conclusion = conclusion
        incident.closed_by = self.actor
        incident.closed_at = timezone.now()
        incident.save()
        return incident


def _lock_lots(lots: QuerySet[Lot]) -> None:
    """Locks the lots in the order of their ids, so a hold and a use of one lot run in turn."""
    list(lots.select_for_update(of=("self",)).order_by("pk"))


def _require_open(incident: Incident) -> Incident:
    """The incident as the database has it now, locked for this transaction."""
    current = Incident.objects.select_for_update().get(pk=incident.pk)
    if current.closed_at is not None:
        raise IncidentNotOpen("Sự cố đã đóng.")
    return current
