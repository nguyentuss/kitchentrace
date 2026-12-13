"""One factory for each table that the tests build rows for."""

from decimal import Decimal

import factory
from django.utils import timezone
from factory.django import DjangoModelFactory

from kitchentrace.accounts.models import Role, User
from kitchentrace.kitchen.models import (
    Batch,
    Delivery,
    Hold,
    Incident,
    Location,
    Lot,
    Serving,
    Supplier,
)

PASSWORD = "TestPass123!"


class UserFactory(DjangoModelFactory):
    class Meta:
        model = User
        skip_postgeneration_save = True

    username = factory.Sequence(lambda n: f"user_{n}")
    role = Role.STAFF

    @factory.post_generation
    def password(self, create, extracted, **kwargs):
        self.set_password(extracted or PASSWORD)
        if create:
            self.save()


class SupplierFactory(DjangoModelFactory):
    class Meta:
        model = Supplier

    name = factory.Sequence(lambda n: f"NCC {n}")


class LocationFactory(DjangoModelFactory):
    class Meta:
        model = Location

    name = factory.Sequence(lambda n: f"Điểm {n}")


class DeliveryFactory(DjangoModelFactory):
    class Meta:
        model = Delivery

    supplier = factory.SubFactory(SupplierFactory)
    received_at = factory.LazyFunction(timezone.now)
    recorded_by = factory.SubFactory(UserFactory)


class LotFactory(DjangoModelFactory):
    class Meta:
        model = Lot

    delivery = factory.SubFactory(DeliveryFactory)
    product = factory.Sequence(lambda n: f"Hàng {n}")
    quantity = Decimal("10")
    unit = "kg"


class BatchFactory(DjangoModelFactory):
    class Meta:
        model = Batch
        skip_postgeneration_save = True

    dish = factory.Sequence(lambda n: f"Món {n}")
    prepared_at = factory.LazyFunction(timezone.now)
    recorded_by = factory.SubFactory(UserFactory)

    @factory.post_generation
    def lots(self, create, extracted, **kwargs):
        self.lots.set(extracted or [LotFactory()])


class ServingFactory(DjangoModelFactory):
    class Meta:
        model = Serving
        skip_postgeneration_save = True

    location = factory.SubFactory(LocationFactory)
    served_at = factory.LazyFunction(timezone.now)
    headcount = 10
    recorded_by = factory.SubFactory(UserFactory)

    @factory.post_generation
    def batches(self, create, extracted, **kwargs):
        self.batches.set(extracted or [BatchFactory()])


class IncidentFactory(DjangoModelFactory):
    class Meta:
        model = Incident

    title = factory.Sequence(lambda n: f"Sự cố {n}")
    description = "Mô tả"
    reported_by = factory.SubFactory(UserFactory)
    reported_at = factory.LazyFunction(timezone.now)


class HoldFactory(DjangoModelFactory):
    class Meta:
        model = Hold

    incident = factory.SubFactory(IncidentFactory)
    lot = factory.SubFactory(LotFactory)
    placed_by = factory.SubFactory(UserFactory)
    placed_at = factory.LazyFunction(timezone.now)
