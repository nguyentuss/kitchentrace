"""The two directions of a trace. Each method reads the database two times at most."""

from dataclasses import dataclass

from django.db.models import Prefetch

from kitchentrace.kitchen.models import Batch, Incident, Lot, Serving, Supplier


@dataclass(frozen=True)
class BatchReach:
    batch: Batch
    servings: tuple[Serving, ...]


@dataclass(frozen=True)
class ForwardTrace:
    lot: Lot
    batches: tuple[BatchReach, ...]
    servings: tuple[Serving, ...]
    headcount: int


@dataclass(frozen=True)
class BatchSource:
    batch: Batch
    lots: tuple[Lot, ...]


@dataclass(frozen=True)
class BackwardTrace:
    serving: Serving
    batches: tuple[BatchSource, ...]
    lots: tuple[Lot, ...]
    suppliers: tuple[Supplier, ...]


class TraceService:
    def forward(self, lot: Lot) -> ForwardTrace:
        servings = Serving.objects.select_related("location").order_by("served_at", "pk")
        batches = Batch.objects.filter(lots=lot).order_by("prepared_at", "pk")
        reach = tuple(
            BatchReach(batch, tuple(batch.servings.all()))
            for batch in batches.prefetch_related(Prefetch("servings", queryset=servings))
        )
        unique = {s.pk: s for r in reach for s in r.servings}
        ordered = tuple(sorted(unique.values(), key=lambda s: (s.served_at, s.pk)))
        return ForwardTrace(lot, reach, ordered, sum(s.headcount for s in ordered))

    def backward(self, serving: Serving) -> BackwardTrace:
        lots = Lot.objects.select_related("delivery__supplier").with_state().order_by("pk")
        batches = Batch.objects.filter(servings=serving).order_by("prepared_at", "pk")
        sources = tuple(
            BatchSource(batch, tuple(batch.lots.all()))
            for batch in batches.prefetch_related(Prefetch("lots", queryset=lots))
        )
        unique = {lot.pk: lot for s in sources for lot in s.lots}
        ordered = tuple(sorted(unique.values(), key=lambda lot: lot.pk))
        suppliers = {lot.delivery.supplier.pk: lot.delivery.supplier for lot in ordered}
        return BackwardTrace(serving, sources, ordered, tuple(suppliers.values()))

    def exposure(self, incident: Incident) -> tuple[Serving, ...]:
        """The servings that got food from a lot that the incident holds or held."""
        servings = Serving.objects.filter(batches__lots__holds__incident=incident).distinct()
        return tuple(servings.select_related("location").order_by("served_at", "pk"))
