from types import SimpleNamespace

import pytest

from tests.factories import (
    BatchFactory,
    HoldFactory,
    IncidentFactory,
    LotFactory,
    ServingFactory,
)


@pytest.fixture
def world(db):
    """A held lot that went into a batch, a serving, and the incident of that serving."""
    lot = LotFactory()
    serving = ServingFactory(batches=[BatchFactory(lots=[lot])])
    incident = IncidentFactory(serving=serving)
    hold = HoldFactory(incident=incident, lot=lot)
    return SimpleNamespace(lot=lot, serving=serving, incident=incident, hold=hold)
