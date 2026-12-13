import pytest
from django.urls import reverse

from tests.factories import BatchFactory, HoldFactory, LotFactory, ServingFactory

PAGES = [
    ("incident_detail", "incident", 10),
    ("trace_lot", "lot", 6),
    ("trace_serving", "serving", 6),
    ("delivery_list", None, 6),
    ("batch_list", None, 6),
    ("serving_list", None, 6),
    ("lot_list", None, 6),
    ("incident_list", None, 6),
]


def _grow(world, rows):
    """Adds rows of each kind around the lot, the serving, and the incident of the world."""
    for _ in range(rows):
        batch = BatchFactory(lots=[world.lot, LotFactory()])
        world.serving.batches.add(batch)
        ServingFactory(batches=[batch])
        HoldFactory(incident=world.incident)


@pytest.mark.parametrize(("name", "arg", "limit"), PAGES, ids=[p[0] for p in PAGES])
def test_query_count_stays_under_the_limit_and_does_not_grow_with_rows(
    client_for, manager, world, django_assert_max_num_queries, name, arg, limit
):
    client = client_for(manager)
    url = reverse(name, args=[getattr(world, arg).pk] if arg else [])
    counts = []
    for rows in (2, 8):
        _grow(world, rows)
        with django_assert_max_num_queries(limit) as queries:
            assert client.get(url).status_code == 200
        counts.append(len(queries))
    assert counts[0] == counts[1]
