from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.urls import path
from django.views.generic import TemplateView

from kitchentrace.web import views

urlpatterns = [
    path("login/", views.Login.as_view(), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("password/", views.PasswordChange.as_view(), name="password_change"),
    path(
        "password/done/",
        auth_views.PasswordChangeDoneView.as_view(),
        name="password_change_done",
    ),
    path("", login_required(TemplateView.as_view(template_name="home.html")), name="home"),
    path("deliveries/", views.DeliveryList.as_view(), name="delivery_list"),
    path("deliveries/new/", views.DeliveryNew.as_view(), name="delivery_new"),
    path("batches/", views.BatchList.as_view(), name="batch_list"),
    path("batches/new/", views.BatchNew.as_view(), name="batch_new"),
    path("servings/", views.ServingList.as_view(), name="serving_list"),
    path("servings/new/", views.ServingNew.as_view(), name="serving_new"),
    path("lots/", views.LotList.as_view(), name="lot_list"),
    path("incidents/new/", views.IncidentNew.as_view(), name="incident_new"),
    path("trace/lot/<int:pk>/", views.TraceLot.as_view(), name="trace_lot"),
    path("trace/serving/<int:pk>/", views.TraceServing.as_view(), name="trace_serving"),
    path("incidents/", views.IncidentList.as_view(), name="incident_list"),
    path("incidents/<int:pk>/", views.IncidentDetail.as_view(), name="incident_detail"),
    path("incidents/<int:pk>/close/", views.IncidentClose.as_view(), name="incident_close"),
    path("incidents/<int:pk>/holds/", views.HoldNew.as_view(), name="hold_new"),
    path("holds/<int:pk>/end/", views.HoldEnd.as_view(), name="hold_end"),
]
