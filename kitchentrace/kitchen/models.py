from django.conf import settings
from django.db import models
from django.db.models import Case, Exists, OuterRef, Q, Value, When
from django.utils import timezone

USER = settings.AUTH_USER_MODEL


class HoldOutcome(models.TextChoices):
    RELEASED = "RELEASED", "Cho dùng lại"
    DISCARDED = "DISCARDED", "Hủy bỏ"


class Supplier(models.Model):
    name = models.CharField("tên", max_length=200, unique=True)

    class Meta:
        verbose_name = verbose_name_plural = "nhà cung cấp"

    def __str__(self) -> str:
        return self.name


class Location(models.Model):
    name = models.CharField("tên", max_length=200, unique=True)

    class Meta:
        verbose_name = verbose_name_plural = "điểm phục vụ"

    def __str__(self) -> str:
        return self.name


class Delivery(models.Model):
    supplier = models.ForeignKey(
        Supplier, models.PROTECT, related_name="deliveries", verbose_name="nhà cung cấp"
    )
    received_at = models.DateTimeField("lúc nhận")
    invoice_ref = models.CharField("số hóa đơn", max_length=100, blank=True)
    recorded_by = models.ForeignKey(
        USER, models.PROTECT, related_name="+", verbose_name="người ghi"
    )

    class Meta:
        verbose_name = verbose_name_plural = "lần nhận hàng"

    def __str__(self) -> str:
        return f"{self.supplier} {timezone.localtime(self.received_at):%d/%m %H:%M}"


def _blocked_lot_ids() -> "models.QuerySet[Hold, int]":
    """The lots that are held now or that a hold discarded."""
    holds = Hold.objects.filter(Q(ended_at__isnull=True) | Q(outcome=HoldOutcome.DISCARDED))
    return holds.values_list("lot_id", flat=True)


class LotState(models.TextChoices):
    AVAILABLE = "AVAILABLE", "Có thể dùng"
    HELD = "HELD", "Đang giữ"
    DISCARDED = "DISCARDED", "Đã hủy"


class LotQuerySet(models.QuerySet["Lot"]):
    def available(self) -> "LotQuerySet":
        return self.exclude(pk__in=_blocked_lot_ids())

    def with_state(self) -> "LotQuerySet":
        holds = Hold.objects.filter(lot=OuterRef("pk"))
        return self.annotate(
            state=Case(
                When(
                    Exists(holds.filter(outcome=HoldOutcome.DISCARDED)),
                    then=Value(LotState.DISCARDED),
                ),
                When(Exists(holds.filter(ended_at__isnull=True)), then=Value(LotState.HELD)),
                default=Value(LotState.AVAILABLE),
            )
        )


class Lot(models.Model):
    delivery = models.ForeignKey(
        Delivery, models.PROTECT, related_name="lots", verbose_name="lần nhận hàng"
    )
    product = models.CharField("sản phẩm", max_length=200)
    supplier_lot_code = models.CharField("mã lô của nhà cung cấp", max_length=100, blank=True)
    quantity = models.DecimalField("số lượng", max_digits=10, decimal_places=2)
    unit = models.CharField("đơn vị", max_length=20)

    objects = LotQuerySet.as_manager()

    class Meta:
        verbose_name = verbose_name_plural = "lô hàng"
        constraints = [
            models.CheckConstraint(condition=Q(quantity__gt=0), name="lot_quantity_positive")
        ]

    def __str__(self) -> str:
        code = f" {self.supplier_lot_code}" if self.supplier_lot_code else ""
        return f"#{self.pk} {self.product}{code}"


class BatchQuerySet(models.QuerySet["Batch"]):
    def servable(self) -> "BatchQuerySet":
        """The batches whose lots are all available."""
        return self.exclude(lots__in=_blocked_lot_ids())


class Batch(models.Model):
    dish = models.CharField("món", max_length=200)
    prepared_at = models.DateTimeField("lúc nấu")
    recorded_by = models.ForeignKey(
        USER, models.PROTECT, related_name="+", verbose_name="người ghi"
    )
    lots = models.ManyToManyField(Lot, related_name="batches", verbose_name="lô hàng")

    objects = BatchQuerySet.as_manager()

    class Meta:
        verbose_name = verbose_name_plural = "mẻ nấu"

    def __str__(self) -> str:
        return f"#{self.pk} {self.dish}"


class Serving(models.Model):
    location = models.ForeignKey(
        Location, models.PROTECT, related_name="servings", verbose_name="điểm phục vụ"
    )
    served_at = models.DateTimeField("lúc phục vụ")
    headcount = models.IntegerField("số suất")
    recorded_by = models.ForeignKey(
        USER, models.PROTECT, related_name="+", verbose_name="người ghi"
    )
    batches = models.ManyToManyField(Batch, related_name="servings", verbose_name="mẻ nấu")

    class Meta:
        verbose_name = verbose_name_plural = "buổi phục vụ"
        constraints = [
            models.CheckConstraint(condition=Q(headcount__gte=1), name="serving_headcount_positive")
        ]

    def __str__(self) -> str:
        return f"#{self.pk} {self.location} {timezone.localtime(self.served_at):%d/%m %H:%M}"


class Incident(models.Model):
    title = models.CharField("tiêu đề", max_length=200)
    description = models.TextField("mô tả")
    serving = models.ForeignKey(
        Serving,
        models.PROTECT,
        null=True,
        blank=True,
        related_name="incidents",
        verbose_name="buổi phục vụ",
    )
    reported_by = models.ForeignKey(
        USER, models.PROTECT, related_name="+", verbose_name="người báo"
    )
    reported_at = models.DateTimeField("lúc báo")
    closed_by = models.ForeignKey(
        USER, models.PROTECT, null=True, blank=True, related_name="+", verbose_name="người đóng"
    )
    closed_at = models.DateTimeField("lúc đóng", null=True, blank=True)
    conclusion = models.TextField("kết luận", blank=True)

    class Meta:
        verbose_name = verbose_name_plural = "sự cố"
        constraints = [
            models.CheckConstraint(
                condition=Q(closed_by__isnull=True, closed_at__isnull=True)
                | Q(closed_by__isnull=False, closed_at__isnull=False),
                name="incident_close_is_complete",
            )
        ]

    def __str__(self) -> str:
        return f"#{self.pk} {self.title}"


class Hold(models.Model):
    incident = models.ForeignKey(
        Incident, models.PROTECT, related_name="holds", verbose_name="sự cố"
    )
    lot = models.ForeignKey(Lot, models.PROTECT, related_name="holds", verbose_name="lô hàng")
    placed_by = models.ForeignKey(USER, models.PROTECT, related_name="+", verbose_name="người giữ")
    placed_at = models.DateTimeField("lúc giữ")
    outcome = models.CharField("kết quả", max_length=16, choices=HoldOutcome.choices, blank=True)
    ended_by = models.ForeignKey(
        USER, models.PROTECT, null=True, blank=True, related_name="+", verbose_name="người kết thúc"
    )
    ended_at = models.DateTimeField("lúc kết thúc", null=True, blank=True)

    class Meta:
        verbose_name = verbose_name_plural = "lệnh giữ"
        constraints = [
            models.UniqueConstraint(
                fields=["lot"], condition=Q(ended_at__isnull=True), name="one_active_hold_per_lot"
            ),
            models.CheckConstraint(
                condition=Q(outcome="", ended_by__isnull=True, ended_at__isnull=True)
                | (~Q(outcome="") & Q(ended_by__isnull=False, ended_at__isnull=False)),
                name="hold_end_is_complete",
            ),
        ]

    def __str__(self) -> str:
        return f"#{self.pk} {self.lot}"
