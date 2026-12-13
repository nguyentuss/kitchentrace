import pytest
from django.core.management import CommandError, call_command

from kitchentrace.accounts.models import User
from kitchentrace.kitchen.models import Batch, Incident, Lot, Serving, Supplier
from kitchentrace.kitchen.services import IncidentService
from kitchentrace.kitchen.tracing import TraceService
from tests.factories import BatchFactory, LotFactory, ServingFactory

# The names of the demo rows in the table of the design
LOTS = {"Thịt heo": "L1", "Gạo": "L2", "Rau cải": "L3"}
BATCHES = {"thịt kho": "B1", "cơm": "B2", "canh cải": "B3"}
SERVINGS = {300: "S1", 120: "S2", 80: "S3"}
SUPPLIERS = {"NCC Hòa Phát": "A", "Rau Xanh Đà Lạt": "B"}

FORWARD = {
    "L1": ({"B1", "B3"}, {"S1", "S2"}, 420),
    "L2": ({"B2"}, {"S1", "S2", "S3"}, 500),
    "L3": ({"B3"}, {"S2"}, 120),
}
BACKWARD = {
    "S1": ({"B1", "B2"}, {"L1", "L2"}, {"A"}),
    "S2": ({"B1", "B2", "B3"}, {"L1", "L2", "L3"}, {"A", "B"}),
    "S3": ({"B2"}, {"L2"}, {"A"}),
}


def _forward(lot):
    trace = TraceService().forward(lot)
    return (
        {BATCHES[r.batch.dish] for r in trace.batches},
        {SERVINGS[s.headcount] for s in trace.servings},
        trace.headcount,
    )


def _backward(serving):
    trace = TraceService().backward(serving)
    return (
        {BATCHES[s.batch.dish] for s in trace.batches},
        {LOTS[lot.product] for lot in trace.lots},
        {SUPPLIERS[s.name] for s in trace.suppliers},
    )


@pytest.mark.usefixtures("seeded")
def test_demo_traces_match_the_design():
    assert {LOTS[lot.product]: _forward(lot) for lot in Lot.objects.all()} == FORWARD
    assert {SERVINGS[s.headcount]: _backward(s) for s in Serving.objects.all()} == BACKWARD


@pytest.mark.usefixtures("seeded")
def test_forward_and_backward_agree():
    service = TraceService()
    servings = list(Serving.objects.all())
    for lot in Lot.objects.all():
        reached = {s.pk for s in service.forward(lot).servings}
        fed = {s.pk for s in servings if lot.pk in {x.pk for x in service.backward(s).lots}}
        assert reached == fed


@pytest.mark.usefixtures("seeded")
def test_exposure_follows_the_held_lots():
    incident = Incident.objects.get()
    manager = User.objects.get(username="demo_manager")
    assert TraceService().exposure(incident) == ()
    IncidentService(manager).hold(incident, Lot.objects.get(product="Rau cải"))
    assert [s.headcount for s in TraceService().exposure(incident)] == [120]


@pytest.mark.usefixtures("seeded")
def test_seed_demo_runs_two_times():
    tables = (User, Supplier, Lot, Batch, Serving, Incident)
    counts = [t.objects.count() for t in tables]
    call_command("seed_demo")
    assert [t.objects.count() for t in tables] == counts == [3, 2, 3, 3, 3, 1]


@pytest.mark.django_db
def test_seed_demo_refuses_the_production_configuration(settings, prod):
    settings.DEMO_DATA_ALLOWED = prod.DEMO_DATA_ALLOWED
    with pytest.raises(CommandError):
        call_command("seed_demo")
    assert not User.objects.exists()


@pytest.mark.django_db
@pytest.mark.parametrize(("batches", "servings"), [(10, 30), (20, 60)])
def test_trace_reads_two_times(django_assert_num_queries, batches, servings):
    lot = LotFactory()
    made = [BatchFactory(lots=[lot, LotFactory()]) for _ in range(batches)]
    wide = ServingFactory(batches=made)
    for n in range(servings - 1):
        ServingFactory(batches=[made[n % batches]])
    service = TraceService()
    with django_assert_num_queries(2):
        forward = service.forward(lot)
        names = {s.location.name for s in forward.servings}
    assert (len(forward.batches), len(forward.servings), len(names)) == (
        batches,
        servings,
        servings,
    )
    with django_assert_num_queries(2):
        backward = service.backward(wide)
        suppliers = {lot.delivery.supplier.name for lot in backward.lots}
    assert (len(backward.batches), len(backward.lots), len(suppliers)) == (
        batches,
        batches + 1,
        batches + 1,
    )
