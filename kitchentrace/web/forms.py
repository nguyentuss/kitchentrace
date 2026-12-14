from collections.abc import Sequence
from decimal import Decimal
from typing import Any

from django import forms
from django.db.models import Q, QuerySet, Subquery
from django.forms import formset_factory
from django.forms.utils import ErrorDict
from django.utils import timezone

from kitchentrace.kitchen.models import Batch, HoldOutcome, Location, Lot, Serving, Supplier

TIME_FORMAT = "%Y-%m-%dT%H:%M"
EMPTY_CHOICE = "- Chọn một mục -"
CHOICES = 100


def _newest(qs: QuerySet[Any], keep: Sequence[int] = ()) -> QuerySet[Any]:
    top = Subquery(qs.values("pk")[:CHOICES])
    return qs.filter(Q(pk__in=top) | Q(pk__in=keep)) if keep else qs.filter(pk__in=top)


def _selected_pks(form: forms.Form, name: str) -> list[int]:
    if not form.is_bound:
        return []
    raw = form.fields[name].widget.value_from_datadict(form.data, form.files, form.add_prefix(name))
    items = raw if isinstance(raw, list | tuple) else [raw]
    pks: list[int] = []
    for item in items:
        try:
            pks.append(int(item))
        except (TypeError, ValueError):
            continue
    return pks


def _cap(form: forms.Form, name: str) -> None:
    field: Any = form.fields[name]
    field.queryset = _newest(field.queryset, _selected_pks(form, name))


def time_field(label: str) -> forms.DateTimeField:
    return forms.DateTimeField(
        label=label,
        initial=timezone.now,
        input_formats=[TIME_FORMAT],
        widget=forms.DateTimeInput(format=TIME_FORMAT, attrs={"type": "datetime-local"}),
    )


def _lot_label(lot: Lot) -> str:
    qty = f"{lot.quantity:f}".rstrip("0").rstrip(".")
    when = timezone.localtime(lot.delivery.received_at)
    return f"{lot} · {qty} {lot.unit} · {lot.delivery.supplier} ({when:%d/%m})"


def _batch_label(batch: Batch) -> str:
    return f"{batch} · {timezone.localtime(batch.prepared_at):%d/%m %H:%M}"


def _serving_label(serving: Serving) -> str:
    dishes = ", ".join(batch.dish for batch in serving.batches.all())
    head = f"{serving} · {serving.headcount} suất"
    return f"{head} · {dishes}" if dishes else head


class LotChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj: Any) -> str:
        return _lot_label(obj)


class LotMultipleChoiceField(forms.ModelMultipleChoiceField):
    def label_from_instance(self, obj: Any) -> str:
        return _lot_label(obj)


class BatchMultipleChoiceField(forms.ModelMultipleChoiceField):
    def label_from_instance(self, obj: Any) -> str:
        return _batch_label(obj)


class ServingChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj: Any) -> str:
        return _serving_label(obj)


def _hint_if_empty(field: forms.ModelChoiceField, text: str) -> None:
    if field.queryset is not None and not field.queryset.exists():
        field.help_text = text


class LotRowForm(forms.Form):
    product = forms.CharField(label="Sản phẩm", max_length=200)
    quantity = forms.DecimalField(
        label="Số lượng", min_value=Decimal("0.01"), max_digits=10, decimal_places=2
    )
    unit = forms.CharField(label="Đơn vị", max_length=20)
    supplier_lot_code = forms.CharField(
        label="Mã lô của nhà cung cấp", max_length=100, required=False
    )


LotRows = formset_factory(LotRowForm, extra=1)


def _drop_lot_row(data: Any, total: int, raw_index: str) -> Any:
    try:
        idx = int(raw_index)
    except ValueError:
        return data
    if total <= 1 or not 0 <= idx < total:
        return data
    rows = data.copy()
    for i in range(idx, total - 1):
        for field in LotRowForm.base_fields:
            cur, nxt = f"lots-{i}-{field}", f"lots-{i + 1}-{field}"
            if nxt in rows:
                rows[cur] = rows[nxt]
            else:
                rows.pop(cur, None)
    for field in LotRowForm.base_fields:
        rows.pop(f"lots-{total - 1}-{field}", None)
    rows["lots-TOTAL_FORMS"] = str(total - 1)
    return rows


class DeliveryForm(forms.Form):
    """A delivery and its lot rows. `add_row` and `remove_row` edit rows and save nothing."""

    supplier = forms.ModelChoiceField(
        Supplier.objects.order_by("name"), label="Nhà cung cấp", empty_label=EMPTY_CHOICE
    )
    received_at = time_field("Lúc nhận")
    invoice_ref = forms.CharField(label="Số hóa đơn", max_length=100, required=False)

    def __init__(self, data: Any = None, *args: Any, **kwargs: Any) -> None:
        super().__init__(data, *args, **kwargs)
        if not self.is_bound:
            _hint_if_empty(
                self.fields["supplier"],  # type: ignore[arg-type]
                "Chưa có nhà cung cấp. Quản trị viên cần tạo trước trong trang Quản trị.",
            )
        adding = data is not None and "add_row" in data
        removing = data is not None and "remove_row" in data
        self.editing = adding or removing
        self.rows = LotRows(data, prefix="lots")
        if adding:
            rows = data.copy()
            rows["lots-TOTAL_FORMS"] = self.rows.total_form_count() + 1
            self.rows = LotRows(rows, prefix="lots")
        elif removing:
            rows = _drop_lot_row(data, self.rows.total_form_count(), data["remove_row"])
            self.rows = LotRows(rows, prefix="lots")
        if self.editing:
            self._errors = ErrorDict()
            self.rows._errors = [ErrorDict() for _ in self.rows.forms]  # type: ignore[attr-defined]
            self.rows._non_form_errors = self.rows.error_class()  # type: ignore[attr-defined]
            for row in self.rows.forms:
                row._errors = ErrorDict()  # type: ignore[attr-defined]

    def is_valid(self) -> bool:
        if self.editing:
            return False
        return super().is_valid() & self.rows.is_valid()


class BatchForm(forms.Form):
    dish = forms.CharField(label="Món", max_length=200)
    prepared_at = time_field("Lúc nấu")
    lots = LotMultipleChoiceField(
        Lot.objects.available().select_related("delivery__supplier").order_by("-pk"),
        label="Lô hàng",
        widget=forms.CheckboxSelectMultiple(attrs={"class": "checks"}),
    )

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        _cap(self, "lots")
        if not self.is_bound:
            _hint_if_empty(
                self.fields["lots"],  # type: ignore[arg-type]
                "Chưa có lô hàng khả dụng. Hãy ghi nhận lần nhận hàng trước.",
            )


class ServingForm(forms.Form):
    location = forms.ModelChoiceField(
        Location.objects.order_by("name"), label="Điểm phục vụ", empty_label=EMPTY_CHOICE
    )
    served_at = time_field("Lúc phục vụ")
    headcount = forms.IntegerField(label="Số suất", min_value=1)
    batches = BatchMultipleChoiceField(
        Batch.objects.servable().order_by("-prepared_at", "-pk"),
        label="Mẻ nấu",
        widget=forms.CheckboxSelectMultiple(attrs={"class": "checks"}),
    )

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        _cap(self, "batches")
        if not self.is_bound:
            _hint_if_empty(
                self.fields["location"],  # type: ignore[arg-type]
                "Chưa có điểm phục vụ. Quản trị viên cần tạo trước trong trang Quản trị.",
            )
            _hint_if_empty(
                self.fields["batches"],  # type: ignore[arg-type]
                "Chưa có mẻ nấu khả dụng. Hãy ghi nhận mẻ nấu trước.",
            )


class IncidentForm(forms.Form):
    title = forms.CharField(
        label="Tiêu đề",
        max_length=200,
        widget=forms.TextInput(attrs={"placeholder": "Ví dụ: Món thịt kho có mùi lạ ở Nhà ăn A"}),
    )
    description = forms.CharField(
        label="Mô tả",
        widget=forms.Textarea(
            attrs={
                "rows": 4,
                "placeholder": "Nêu biểu hiện, thời điểm phát hiện, số người ảnh hưởng (nếu có).",
            }
        ),
    )
    serving = ServingChoiceField(
        Serving.objects.select_related("location")
        .prefetch_related("batches")
        .order_by("-served_at", "-pk"),
        label="Buổi phục vụ liên quan (không bắt buộc)",
        required=False,
        empty_label="- Không gắn buổi phục vụ -",
    )

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        _cap(self, "serving")


class HoldForm(forms.Form):
    lot = LotChoiceField(
        Lot.objects.available().select_related("delivery__supplier").order_by("-pk"),
        label="Lô cần giữ",
        empty_label=EMPTY_CHOICE,
    )

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        _cap(self, "lot")
        if not self.is_bound:
            _hint_if_empty(
                self.fields["lot"],  # type: ignore[arg-type]
                "Không còn lô hàng khả dụng để giữ.",
            )


class EndHoldForm(forms.Form):
    outcome = forms.ChoiceField(choices=HoldOutcome.choices, label="Kết quả")


class CloseForm(forms.Form):
    conclusion = forms.CharField(label="Kết luận", widget=forms.Textarea(attrs={"rows": 4}))
