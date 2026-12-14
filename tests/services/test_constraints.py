import pytest
from django.db import IntegrityError
from django.db.models import ProtectedError
from django.utils import timezone

from tests.factories import HoldFactory, IncidentFactory, LotFactory, ServingFactory, UserFactory


@pytest.mark.django_db
def test_one_active_hold_per_lot():
    lot = LotFactory()
    HoldFactory(lot=lot, outcome="RELEASED", ended_by=UserFactory(), ended_at=timezone.now())
    HoldFactory(lot=lot)
    with pytest.raises(IntegrityError, match=r"(?i)one_active_hold_per_lot|unique"):
        HoldFactory(lot=lot)


@pytest.mark.django_db
def test_hold_end_is_complete():
    with pytest.raises(IntegrityError, match="hold_end_is_complete"):
        HoldFactory(outcome="DISCARDED")


@pytest.mark.django_db
def test_incident_close_is_complete():
    with pytest.raises(IntegrityError, match="incident_close_is_complete"):
        IncidentFactory(closed_at=timezone.now())


@pytest.mark.django_db
def test_lot_quantity_positive():
    with pytest.raises(IntegrityError, match="lot_quantity_positive"):
        LotFactory(quantity=0)


@pytest.mark.django_db
def test_serving_headcount_positive():
    with pytest.raises(IntegrityError, match="serving_headcount_positive"):
        ServingFactory(headcount=0)


@pytest.mark.django_db
def test_a_needed_row_stays():
    lot = LotFactory()
    with pytest.raises(ProtectedError):
        lot.delivery.delete()
