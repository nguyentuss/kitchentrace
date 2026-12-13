from decimal import Decimal
from typing import Any

from django import forms
from django.forms import formset_factory
from django.utils import timezone

from kitchentrace.kitchen.models import Batch, HoldOutcome, Location, Lot, Serving, Supplier

TIME_FORMAT = "%Y-%m-%dT%H:%M"
EMPTY_CHOICE = "- Chọn một mục -"


def time_field(label: str) -> forms.DateTimeField:
    return forms.DateTimeField(
        label=label,
        initial=timezone.now,
        input_formats=[TIME_FORMAT],
        widget=forms.DateTimeInput(format=TIME_FORMAT, attrs={"type": "datetime-local"}),
    )


class LotRowForm(forms.Form):
    product = forms.CharField(label="Sản phẩm", max_length=200)
    quantity = forms.DecimalField(
        label="Số lượng", min_value=Decimal("0.01"), max_digits=10, decimal_places=2
    )
    unit = forms.CharField(label="Đơn vị", max_length=20)
    supplier_lot_code = forms.CharField(
        label="Mã lô của nhà cung cấp", max_length=100, required=False
    )


LotRows = formset_factory(LotRowForm, extra=2)


class DeliveryForm(forms.Form):
    """A delivery and its lot rows. The button `add_row` shows one more row and saves nothing."""

    supplier = forms.ModelChoiceField(
        Supplier.objects.order_by("name"), label="Nhà cung cấp", empty_label=EMPTY_CHOICE
    )
    received_at = time_field("Lúc nhận")
    invoice_ref = forms.CharField(label="Số hóa đơn", max_length=100, required=False)

    def __init__(self, data: Any = None, *args: Any, **kwargs: Any) -> None:
        super().__init__(data, *args, **kwargs)
        self.adding = data is not None and "add_row" in data
        self.rows = LotRows(data, prefix="lots")
        if self.adding:
            rows = data.copy()
            rows["lots-TOTAL_FORMS"] = self.rows.total_form_count() + 1
            self.rows = LotRows(rows, prefix="lots")

    def is_valid(self) -> bool:
        valid = super().is_valid() & self.rows.is_valid()
        return valid and not self.adding


class BatchForm(forms.Form):
    dish = forms.CharField(label="Món", max_length=200)
    prepared_at = time_field("Lúc nấu")
    lots = forms.ModelMultipleChoiceField(
        Lot.objects.available().order_by("-pk"),
        label="Lô hàng",
        widget=forms.CheckboxSelectMultiple,
    )


class ServingForm(forms.Form):
    location = forms.ModelChoiceField(
        Location.objects.order_by("name"), label="Điểm phục vụ", empty_label=EMPTY_CHOICE
    )
    served_at = time_field("Lúc phục vụ")
    headcount = forms.IntegerField(label="Số suất", min_value=1)
    batches = forms.ModelMultipleChoiceField(
        Batch.objects.servable().order_by("-prepared_at", "-pk"),
        label="Mẻ nấu",
        widget=forms.CheckboxSelectMultiple,
    )


class IncidentForm(forms.Form):
    title = forms.CharField(label="Tiêu đề", max_length=200)
    description = forms.CharField(label="Mô tả", widget=forms.Textarea)
    serving = forms.ModelChoiceField(
        Serving.objects.select_related("location").order_by("-served_at"),
        label="Buổi phục vụ liên quan",
        required=False,
        empty_label=EMPTY_CHOICE,
    )


class HoldForm(forms.Form):
    lot = forms.ModelChoiceField(
        Lot.objects.available().order_by("-pk"), label="Lô cần giữ", empty_label=EMPTY_CHOICE
    )


class EndHoldForm(forms.Form):
    outcome = forms.ChoiceField(choices=HoldOutcome.choices, label="Kết quả")


class CloseForm(forms.Form):
    conclusion = forms.CharField(label="Kết luận", widget=forms.Textarea)
