"""Loads the demo data set. A second run adds no row, and the production configuration stops it."""

from datetime import timedelta
from decimal import Decimal
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from kitchentrace.accounts.models import Role, User
from kitchentrace.kitchen.models import Delivery, Location, Supplier
from kitchentrace.kitchen.services import CaptureService, IncidentService, LotInput

PASSWORD = "DemoPass123!"  # noqa: S105  Demo data only
FIRST_INVOICE = "HD-0610-HP"


class Command(BaseCommand):
    help = "Load the demo data set: one user for each role, three lots, three batches, three servings, one incident."

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.DEMO_DATA_ALLOWED:
            raise CommandError("The production configuration loads no demo data.")
        users = {}
        for role in Role:
            user, _ = User.objects.get_or_create(username=f"demo_{role.lower()}")
            user.role = role
            user.set_password(PASSWORD)
            user.save()
            users[role] = user
        supplier_a, _ = Supplier.objects.get_or_create(name="NCC Hòa Phát")
        supplier_b, _ = Supplier.objects.get_or_create(name="Rau Xanh Đà Lạt")
        day, _ = Location.objects.get_or_create(name="Line 1 (ngày)")
        night, _ = Location.objects.get_or_create(name="Line 2 (đêm)")
        if Delivery.objects.filter(invoice_ref=FIRST_INVOICE).exists():
            self.stdout.write("The demo data is already there.")
            return

        start = timezone.now().replace(minute=0, second=0, microsecond=0) - timedelta(days=2)
        capture = CaptureService(users[Role.STAFF])
        d1 = capture.record_delivery(
            supplier_a,
            start,
            [
                LotInput("Thịt heo", Decimal("40"), "kg", "LOT-HP-0610-A"),
                LotInput("Gạo", Decimal("50"), "kg"),
            ],
            invoice_ref=FIRST_INVOICE,
        )
        d2 = capture.record_delivery(
            supplier_b, start, [LotInput("Rau cải", Decimal("15"), "kg")], invoice_ref="HD-0610-X"
        )
        l1, l2 = d1.lots.order_by("pk")
        l3 = d2.lots.get()
        cook = start + timedelta(hours=2)
        b1 = capture.record_batch("thịt kho", cook, [l1])
        b2 = capture.record_batch("cơm", cook, [l2])
        b3 = capture.record_batch("canh cải", cook, [l1, l3])
        s1 = capture.record_serving(day, cook + timedelta(hours=2), 300, [b1, b2])
        capture.record_serving(night, cook + timedelta(hours=10), 120, [b1, b2, b3])
        capture.record_serving(day, cook + timedelta(hours=24), 80, [b2])
        IncidentService(users[Role.STAFF]).report(
            "Nhiều người đau bụng sau bữa trưa",
            "Ba công nhân Line 1 báo đau bụng sau bữa trưa.",
            serving=s1,
        )
        self.stdout.write("Loaded the demo data.")
