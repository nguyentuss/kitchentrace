from typing import Any

from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.contrib.auth.mixins import AccessMixin
from django.db.models import Count, Q
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.views.generic import DetailView, FormView, ListView

from kitchentrace.accounts.policy import Permission, allows
from kitchentrace.kitchen.errors import RuleError
from kitchentrace.kitchen.models import (
    Batch,
    Delivery,
    Hold,
    HoldOutcome,
    Incident,
    Lot,
    Serving,
)
from kitchentrace.kitchen.services import CaptureService, IncidentService, LotInput
from kitchentrace.kitchen.tracing import TraceService
from kitchentrace.web import forms

ROWS = 100


class Guarded(AccessMixin):
    """A visitor goes to the login page, and a user with the wrong role gets 403."""

    permission: Permission

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        user = request.user
        if not (user.is_authenticated and allows(user.role, self.permission)):
            return self.handle_no_permission()
        return super().dispatch(request, *args, **kwargs)  # type: ignore[misc]


class Rows(Guarded, ListView):
    """The newest rows of one table."""

    permission = Permission.RECORD
    search_fields: tuple[str, ...] = ()

    def get_queryset(self) -> Any:
        qs = super().get_queryset()
        q = self.request.GET.get("q", "").strip()
        if q and self.search_fields:
            match = Q()
            for field in self.search_fields:
                match |= Q(**{f"{field}__icontains": q})
            qs = qs.filter(match).distinct()
        return qs[:ROWS]

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        return super().get_context_data(q=self.request.GET.get("q", "").strip(), **kwargs)


class DeliveryList(Rows):
    template_name = "delivery_list.html"
    queryset = (
        Delivery.objects.select_related("supplier")
        .annotate(lot_count=Count("lots"))
        .order_by("-received_at", "-pk")
    )


class BatchList(Rows):
    template_name = "batch_list.html"
    search_fields = ("dish", "lots__product", "lots__supplier_lot_code")
    queryset = Batch.objects.prefetch_related("lots").order_by("-prepared_at", "-pk")


class ServingList(Rows):
    template_name = "serving_list.html"
    search_fields = ("location__name", "batches__dish")
    queryset = (
        Serving.objects.select_related("location")
        .prefetch_related("batches")
        .order_by("-served_at", "-pk")
    )


class LotList(Rows):
    template_name = "lot_list.html"
    search_fields = (
        "product",
        "supplier_lot_code",
        "delivery__supplier__name",
        "delivery__invoice_ref",
    )
    queryset = Lot.objects.select_related("delivery__supplier").with_state().order_by("-pk")


class IncidentList(Rows):
    permission = Permission.INVESTIGATE
    template_name = "incident_list.html"
    search_fields = ("title", "description", "serving__location__name")
    queryset = (
        Incident.objects.select_related("serving__location")
        .annotate(hold_count=Count("holds"))
        .order_by("-reported_at", "-pk")
    )


class Record(Guarded, FormView):
    """A form that records one event through one service method."""

    permission = Permission.RECORD
    template_name = "form.html"
    title: str
    submit = "Lưu"

    def save(self, form: Any) -> object:
        raise NotImplementedError

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        return super().get_context_data(
            title=self.title, submit=self.submit, cancel_url=self.success_url, **kwargs
        )

    def form_valid(self, form: Any) -> HttpResponse:
        try:
            self.save(form)
        except RuleError as error:
            form.add_error(None, str(error))
            return self.form_invalid(form)
        messages.success(self.request, "Đã lưu.")
        return super().form_valid(form)


class DeliveryNew(Record):
    title = "Ghi nhận lần nhận hàng"
    template_name = "delivery_form.html"
    form_class = forms.DeliveryForm
    success_url = reverse_lazy("delivery_list")

    def save(self, form: Any) -> object:
        data = form.cleaned_data
        lots = [LotInput(**row) for row in form.rows.cleaned_data if row]
        service = CaptureService(self.request.user)  # type: ignore[arg-type]
        return service.record_delivery(
            data["supplier"], data["received_at"], lots, data["invoice_ref"]
        )


class BatchNew(Record):
    title = "Ghi nhận mẻ nấu"
    form_class = forms.BatchForm
    success_url = reverse_lazy("batch_list")

    def save(self, form: Any) -> object:
        data = form.cleaned_data
        service = CaptureService(self.request.user)  # type: ignore[arg-type]
        return service.record_batch(data["dish"], data["prepared_at"], data["lots"])


class ServingNew(Record):
    title = "Ghi nhận buổi phục vụ"
    form_class = forms.ServingForm
    success_url = reverse_lazy("serving_list")

    def save(self, form: Any) -> object:
        data = form.cleaned_data
        service = CaptureService(self.request.user)  # type: ignore[arg-type]
        return service.record_serving(
            data["location"], data["served_at"], data["headcount"], data["batches"]
        )


class IncidentNew(Record):
    title = "Báo sự cố"
    submit = "Báo sự cố"
    form_class = forms.IncidentForm
    success_url = reverse_lazy("home")
    incident: Incident

    def save(self, form: Any) -> object:
        data = form.cleaned_data
        service = IncidentService(self.request.user)  # type: ignore[arg-type]
        self.incident = service.report(data["title"], data["description"], data["serving"])
        return self.incident

    def get_success_url(self) -> str:
        user: Any = self.request.user
        if allows(user.role, Permission.INVESTIGATE):
            return reverse("incident_detail", args=[self.incident.pk])
        return super().get_success_url()


class TraceLot(Guarded, DetailView):
    permission = Permission.INVESTIGATE
    template_name = "trace_lot.html"
    queryset = Lot.objects.select_related("delivery__supplier").with_state()

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        trace = TraceService().forward(self.object)
        incidents = (
            Incident.objects.filter(Q(holds__lot=self.object) | Q(serving__in=trace.servings))
            .distinct()
            .order_by("-reported_at", "-pk")
        )
        return super().get_context_data(trace=trace, incidents=incidents, **kwargs)


class TraceServing(Guarded, DetailView):
    permission = Permission.INVESTIGATE
    template_name = "trace_serving.html"
    queryset = Serving.objects.select_related("location")

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        return super().get_context_data(trace=TraceService().backward(self.object), **kwargs)


class IncidentDetail(Guarded, DetailView):
    permission = Permission.INVESTIGATE
    template_name = "incident_detail.html"
    queryset = Incident.objects.select_related("serving__location", "reported_by", "closed_by")

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        incident = self.object
        trace = TraceService()
        exposed = trace.exposure(incident)
        context = {
            "holds": incident.holds.select_related("lot").order_by("pk"),
            "backward": incident.serving and trace.backward(incident.serving),
            "exposed": exposed,
            "exposed_headcount": sum(s.headcount for s in exposed),
            "hold_form": forms.HoldForm(),
            "end_form": forms.EndHoldForm(),
            "close_form": forms.CloseForm(),
        }
        return super().get_context_data(**context | kwargs)


class IncidentAction(IncidentDetail):
    """A POST that calls one service method, and shows the incident again when it fails."""

    http_method_names = ["post"]
    form_class: type[Any]
    context_name: str

    def act(self, incident: Incident, data: dict[str, Any]) -> None:
        raise NotImplementedError

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        self.object = incident = self.get_incident()
        form = self.form_class(request.POST)
        if form.is_valid():
            try:
                self.act(incident, form.cleaned_data)
            except RuleError as error:
                form.add_error(None, str(error))
            else:
                return redirect("incident_detail", pk=incident.pk)
        return self.render_to_response(self.get_context_data(**{self.context_name: form}))

    def get_incident(self) -> Incident:
        return self.get_object()


class HoldNew(IncidentAction):
    form_class = forms.HoldForm
    context_name = "hold_form"

    def act(self, incident: Incident, data: dict[str, Any]) -> None:
        IncidentService(self.request.user).hold(incident, data["lot"])  # type: ignore[arg-type]


class HoldEnd(IncidentAction):
    form_class = forms.EndHoldForm
    context_name = "end_form"

    def get_incident(self) -> Incident:
        self.hold = get_object_or_404(Hold, pk=self.kwargs["pk"])
        return self.get_queryset().get(pk=self.hold.incident_id)

    def act(self, incident: Incident, data: dict[str, Any]) -> None:
        IncidentService(self.request.user).end_hold(  # type: ignore[arg-type]
            self.hold, HoldOutcome(data["outcome"])
        )


class IncidentClose(IncidentAction):
    form_class = forms.CloseForm
    context_name = "close_form"

    def act(self, incident: Incident, data: dict[str, Any]) -> None:
        IncidentService(self.request.user).close(incident, data["conclusion"])  # type: ignore[arg-type]


class Login(auth_views.LoginView):
    template_name = "form.html"
    extra_context = {"title": "Đăng nhập", "submit": "Đăng nhập"}


class PasswordChange(auth_views.PasswordChangeView):
    template_name = "form.html"
    extra_context = {"title": "Đổi mật khẩu", "submit": "Đổi mật khẩu"}
