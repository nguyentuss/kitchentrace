from decimal import Decimal

import pytest
from django.utils import timezone

from kitchentrace.kitchen.errors import (
    BatchNotServable,
    EmptyLink,
    HoldNotActive,
    HoldStillActive,
    IncidentNotOpen,
    LotNotUsable,
)
from kitchentrace.kitchen.models import HoldOutcome, Lot
from kitchentrace.kitchen.services import CaptureService, IncidentService, LotInput
from tests.factories import (
    BatchFactory,
    HoldFactory,
    IncidentFactory,
    LocationFactory,
    LotFactory,
    SupplierFactory,
)

NOW = timezone.now()


@pytest.fixture
def capture(staff):
    return CaptureService(staff)


@pytest.fixture
def incidents(manager):
    return IncidentService(manager)


def _discard(hold, actor):
    return IncidentService(actor).end_hold(hold, HoldOutcome.DISCARDED)


def test_writes_record_the_actor(staff, capture):
    delivery = capture.record_delivery(
        SupplierFactory(), NOW, [LotInput("Gạo", Decimal("5"), "kg")], invoice_ref="HD-1"
    )
    batch = capture.record_batch("cơm", NOW, list(delivery.lots.all()))
    serving = capture.record_serving(LocationFactory(), NOW, 40, [batch])
    assert {delivery.recorded_by, batch.recorded_by, serving.recorded_by} == {staff}
    assert delivery.lots.get().product == "Gạo"
    assert list(serving.batches.all()) == [batch]


def test_batch_uses_only_available_lots(capture, manager):
    held = HoldFactory().lot
    discarded = _discard(HoldFactory(), manager).lot
    for lot in (held, discarded):
        with pytest.raises(LotNotUsable):
            capture.record_batch("cơm", NOW, [LotFactory(), lot])


def test_serving_uses_only_servable_batches(capture):
    batch = BatchFactory(lots=[LotFactory(), HoldFactory().lot])
    with pytest.raises(BatchNotServable):
        capture.record_serving(LocationFactory(), NOW, 10, [BatchFactory(), batch])


def test_hold_needs_open_incident_and_available_lot(incidents, manager):
    closed = IncidentFactory(closed_by=manager, closed_at=NOW)
    with pytest.raises(IncidentNotOpen):
        incidents.hold(closed, LotFactory())
    lot = HoldFactory().lot
    with pytest.raises(LotNotUsable):
        incidents.hold(IncidentFactory(), lot)


def test_incident_closes_after_each_hold_ended(incidents, manager):
    hold = incidents.hold(IncidentFactory(), LotFactory())
    with pytest.raises(HoldStillActive):
        incidents.close(hold.incident, "Chưa xong")
    incidents.end_hold(hold, HoldOutcome.RELEASED)
    incident = incidents.close(hold.incident, "Không do thực phẩm")
    assert (incident.closed_by, incident.conclusion) == (manager, "Không do thực phẩm")
    with pytest.raises(IncidentNotOpen):
        incidents.close(incident, "Lần hai")


@pytest.mark.parametrize("record", ["delivery", "batch", "serving"])
def test_each_event_needs_a_link(capture, record):
    calls = {
        "delivery": lambda: capture.record_delivery(SupplierFactory(), NOW, []),
        "batch": lambda: capture.record_batch("cơm", NOW, []),
        "serving": lambda: capture.record_serving(LocationFactory(), NOW, 10, []),
    }
    with pytest.raises(EmptyLink):
        calls[record]()


def test_lot_state_follows_the_end_of_its_hold(incidents):
    released, discarded = LotFactory(), LotFactory()
    for lot, outcome in ((released, HoldOutcome.RELEASED), (discarded, HoldOutcome.DISCARDED)):
        hold = incidents.hold(IncidentFactory(), lot)
        assert not Lot.objects.filter(pk=lot.pk).available().exists()
        incidents.end_hold(hold, outcome)
    assert set(Lot.objects.available()) == {released}


def test_a_hold_ends_one_time(incidents):
    hold = incidents.hold(IncidentFactory(), LotFactory())
    incidents.end_hold(hold, HoldOutcome.DISCARDED)
    with pytest.raises(HoldNotActive):
        incidents.end_hold(hold, HoldOutcome.RELEASED)
