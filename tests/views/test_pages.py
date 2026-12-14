from datetime import UTC, datetime
from html.parser import HTMLParser

import pytest
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from kitchentrace.accounts.models import Role
from kitchentrace.kitchen.models import Batch, Delivery, HoldOutcome, Incident, Lot, Serving
from tests.factories import (
    BatchFactory,
    HoldFactory,
    LocationFactory,
    LotFactory,
    ServingFactory,
    SupplierFactory,
    UserFactory,
)
from tests.views.routes import ROUTES, Route

STAMP = "2026-06-10T08:00"


def _offers(html, field, pk):
    return f'name="{field}" value="{pk}"' in html


def _post(client, name, data, *args):
    return client.post(reverse(name, args=args), data)


class _Page(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.fields, self.label_for, self.tables, self.headers = [], set(), 0, 0
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in ("input", "select", "textarea") and attrs.get("type") not in ("hidden", "submit"):
            self.fields.append(attrs.get("id"))
        elif tag == "label" and attrs.get("for"):
            self.label_for.add(attrs["for"])
        elif tag == "table":
            self.tables += 1
        elif tag == "th":
            self.headers += 1


@pytest.mark.parametrize(
    "route",
    [r for r in ROUTES if "GET" in r.methods and r.name not in ("logout",)],
    ids=lambda r: r.name,
)
def test_each_field_has_a_vietnamese_label_and_each_table_has_headers(
    client_for, world, route: Route
):
    args = [getattr(world, route.arg).pk] if route.arg else []
    html = (
        client_for(UserFactory(role=Role.MANAGER))
        .get(reverse(route.name, args=args))
        .content.decode()
    )
    page = _Page(html)
    assert set(page.fields) <= page.label_for
    assert "Select an option" not in html
    assert page.tables == 0 or page.headers > 0


def test_home_shows_only_the_links_of_the_role(client_for, staff, manager):
    staff_page = client_for(staff).get(reverse("home")).content.decode()
    assert reverse("incident_new") in staff_page
    assert f'href="{reverse("incident_list")}"' not in staff_page
    assert (
        f'href="{reverse("incident_list")}"'
        in client_for(manager).get(reverse("home")).content.decode()
    )


def test_lot_list_shows_states_and_trace_links_for_a_manager(client_for, staff, manager):
    discarded = HoldFactory(outcome=HoldOutcome.DISCARDED, ended_by=staff, ended_at=timezone.now())
    held, free = HoldFactory().lot, LotFactory()
    html = client_for(manager).get(reverse("lot_list")).content.decode()
    for text in ("Đang giữ", "Đã hủy", "Có thể dùng"):
        assert text in html
    for lot in (held, free, discarded.lot):
        assert reverse("trace_lot", args=[lot.pk]) in html
    assert "Truy vết" not in client_for(staff).get(reverse("lot_list")).content.decode()


def test_batch_form_does_not_offer_a_held_lot(client_for, staff, world):
    free = LotFactory()
    html = client_for(staff).get(reverse("batch_new")).content.decode()
    assert _offers(html, "lots", free.pk)
    assert not _offers(html, "lots", world.lot.pk)


def test_serving_form_does_not_offer_a_batch_with_a_held_lot(client_for, staff, world):
    free = BatchFactory()
    html = client_for(staff).get(reverse("serving_new")).content.decode()
    assert _offers(html, "batches", free.pk)
    assert not _offers(html, "batches", world.serving.batches.get().pk)


def test_a_rule_error_shows_as_a_form_error(client_for, staff):
    response = _post(
        client_for(staff),
        "delivery_new",
        {
            "supplier": SupplierFactory().pk,
            "received_at": STAMP,
            "lots-TOTAL_FORMS": 1,
            "lots-INITIAL_FORMS": 0,
        },
    )
    assert response.status_code == 200
    assert "Cần ít nhất một lô hàng." in response.content.decode()
    assert Delivery.objects.count() == 0


def test_closing_with_an_active_hold_shows_the_error_on_the_incident(client_for, manager, world):
    response = _post(client_for(manager), "incident_close", {"conclusion": "x"}, world.incident.pk)
    assert response.status_code == 200
    html = response.content.decode()
    assert '<details class="panel" open>' in html
    assert "Hãy kết thúc mọi lệnh giữ" in html
    assert Incident.objects.get().closed_at is None


def test_a_hold_that_ended_cannot_end_again(client_for, manager, world):
    client = client_for(manager)
    _post(client, "hold_end", {"outcome": "RELEASED"}, world.hold.pk)
    response = _post(client, "hold_end", {"outcome": "DISCARDED"}, world.hold.pk)
    assert "Lệnh giữ này đã kết thúc." in response.content.decode()


@pytest.mark.parametrize(("total", "rows"), [(2, 3), ("hai", 1)])
def test_add_row_button_shows_one_more_lot_row_and_saves_nothing(client_for, staff, total, rows):
    data = {
        "lots-TOTAL_FORMS": total,
        "lots-INITIAL_FORMS": 0,
        "add_row": "1",
        "lots-0-product": "Gạo",
    }
    response = _post(client_for(staff), "delivery_new", data)
    html = response.content.decode()
    assert response.status_code == 200
    assert html.count("<legend>Lô ") == rows
    assert 'class="errorlist"' not in html
    assert Delivery.objects.count() == 0


def test_remove_row_drops_chosen_lot_and_keeps_remaining_values(client_for, staff):
    data = {
        "lots-TOTAL_FORMS": 2,
        "lots-INITIAL_FORMS": 0,
        "lots-0-product": "Gạo",
        "lots-1-product": "Rau",
        "lots-1-unit": "kg",
        "remove_row": "0",
    }
    html = _post(client_for(staff), "delivery_new", data).content.decode()
    assert html.count("<legend>Lô ") == 1
    assert 'value="Rau"' in html
    assert 'value="Gạo"' not in html
    assert 'class="errorlist"' not in html
    assert Delivery.objects.count() == 0

    for total, index, expected in ((1, "x", 1), (1, "0", 1), (2, "5", 2)):
        bad = _post(
            client_for(staff),
            "delivery_new",
            {"lots-TOTAL_FORMS": total, "lots-INITIAL_FORMS": 0, "remove_row": index},
        ).content.decode()
        assert bad.count("<legend>Lô ") == expected
    assert bad.index('<button type="submit"') < bad.index('name="remove_row"')


def test_time_shows_in_the_time_zone_of_the_configuration(client_for, manager):
    serving = ServingFactory(served_at=datetime(2026, 6, 10, 4, 30, tzinfo=UTC))
    html = client_for(manager).get(reverse("trace_serving", args=[serving.pk])).content.decode()
    assert "10/06/2026 11:30" in html
    assert "04:30" not in html


def test_trace_page_of_a_lot_shows_batches_servings_and_headcount(client_for, manager, world):
    html = client_for(manager).get(reverse("trace_lot", args=[world.lot.pk])).content.decode()
    assert "Tổng số suất: <strong>10</strong>" in html
    assert reverse("trace_serving", args=[world.serving.pk]) in html


def test_use_cases_run_through_the_pages_with_plain_posts(staff, manager):
    cook, boss = Client(), Client()
    cook.force_login(staff)
    boss.force_login(manager)
    supplier, location = SupplierFactory(), LocationFactory()
    ServingFactory().delete()  # The id counter moves on, as it does between tests on PostgreSQL
    delivery = {
        "supplier": supplier.pk,
        "received_at": STAMP,
        "lots-TOTAL_FORMS": 3,
        "lots-INITIAL_FORMS": 0,
        "lots-0-product": "Gạo",
        "lots-0-quantity": "5",
        "lots-0-unit": "kg",
        "lots-1-product": "Rau",
        "lots-1-quantity": "2",
        "lots-1-unit": "kg",
    }
    assert _post(cook, "delivery_new", delivery).url == reverse("delivery_list")
    rice, greens = Lot.objects.filter(delivery__supplier=supplier).order_by("pk")
    assert _post(
        cook, "batch_new", {"dish": "Cơm", "prepared_at": STAMP, "lots": [rice.pk]}
    ).url == reverse("batch_list")
    batch = Batch.objects.get(dish="Cơm")
    serving = {"location": location.pk, "served_at": STAMP, "headcount": 50, "batches": [batch.pk]}
    assert _post(cook, "serving_new", serving).url == reverse("serving_list")
    report = {
        "title": "Đau bụng",
        "description": "Ba người",
        "serving": Serving.objects.get(location=location).pk,
    }
    incident = _post(cook, "incident_new", report)
    assert incident.url == reverse("home")
    pk = Incident.objects.get().pk

    assert _post(boss, "hold_new", {"lot": rice.pk}, pk).url == reverse(
        "incident_detail", args=[pk]
    )
    assert not _offers(cook.get(reverse("batch_new")).content.decode(), "lots", rice.pk)
    assert not _offers(cook.get(reverse("serving_new")).content.decode(), "batches", batch.pk)
    trace = boss.get(reverse("trace_lot", args=[rice.pk])).content.decode()
    assert "Số mẻ nấu: <strong>1</strong>" in trace
    assert "Số buổi phục vụ: <strong>1</strong>" in trace
    assert "Tổng số suất: <strong>50</strong>" in trace
    assert _post(boss, "hold_end", {"outcome": "DISCARDED"}, rice.holds.get().pk).status_code == 302
    assert _post(boss, "incident_close", {"conclusion": "Do gạo"}, pk).status_code == 302
    assert "Đã đóng" in boss.get(reverse("incident_list")).content.decode()
    assert "Đã hủy" in boss.get(reverse("lot_list")).content.decode()
    assert cook.get(reverse("incident_list")).status_code == 403
    assert greens.holds.count() == 0


def test_list_search_filters_lots_batches_servings_and_incidents(client_for, manager):
    client = client_for(manager)
    target = LotFactory(product="Thịt bò", supplier_lot_code="LOT-BEEF-99")
    LotFactory(product="Gạo")
    batch = BatchFactory(dish="Phở bò", lots=[target])
    BatchFactory(dish="Cháo gà")
    serving = ServingFactory(location=LocationFactory(name="Nhà ăn A"), batches=[batch])
    ServingFactory(location=LocationFactory(name="Nhà ăn B"))
    _post(
        client,
        "incident_new",
        {"title": "Nghi thịt bò", "description": "Đau bụng", "serving": serving.pk},
    )
    _post(
        client, "incident_new", {"title": "Khác", "description": "Không liên quan", "serving": ""}
    )

    lots_html = client.get(reverse("lot_list"), {"q": "LOT-BEEF-99"}).content.decode()
    assert "Thịt bò" in lots_html
    assert "Gạo" not in lots_html

    batches_html = client.get(reverse("batch_list"), {"q": "LOT-BEEF-99"}).content.decode()
    assert "Phở bò" in batches_html
    assert "Cháo gà" not in batches_html

    servings_html = client.get(reverse("serving_list"), {"q": "Phở bò"}).content.decode()
    assert "Nhà ăn A" in servings_html
    assert "Nhà ăn B" not in servings_html

    incidents_html = client.get(reverse("incident_list"), {"q": "Nghi thịt bò"}).content.decode()
    assert "Nghi thịt bò" in incidents_html
    assert "Khác" not in incidents_html


def test_incident_detail_shows_total_exposed_headcount(client_for, manager, world):
    ServingFactory(headcount=25, batches=[world.serving.batches.get()])
    html = (
        client_for(manager)
        .get(reverse("incident_detail", args=[world.incident.pk]))
        .content.decode()
    )
    assert "Tổng số suất: <strong>35</strong>" in html


def test_incident_detail_offers_inline_hold_only_for_available_backward_lots(
    client_for, manager, world
):
    free = LotFactory(product="Rau muống")
    world.serving.batches.get().lots.add(free)
    client = client_for(manager)
    url = reverse("incident_detail", args=[world.incident.pk])
    html = client.get(url).content.decode()
    assert f'<input type="hidden" name="lot" value="{free.pk}">' in html
    assert f'<input type="hidden" name="lot" value="{world.lot.pk}">' not in html
    assert _post(client, "hold_new", {"lot": free.pk}, world.incident.pk).url == url
    assert (
        f'<input type="hidden" name="lot" value="{free.pk}">'
        not in client.get(url).content.decode()
    )


def test_record_forms_show_choice_context_empty_hints_and_cancel_link(client_for, staff):
    client = client_for(staff)

    delivery_html = client.get(reverse("delivery_new")).content.decode()
    assert "Chưa có nhà cung cấp." in delivery_html
    assert f'href="{reverse("delivery_list")}"' in delivery_html

    batch_html = client.get(reverse("batch_new")).content.decode()
    assert "Chưa có lô hàng khả dụng." in batch_html
    assert f'href="{reverse("batch_list")}"' in batch_html

    serving_html = client.get(reverse("serving_new")).content.decode()
    assert "Chưa có điểm phục vụ." in serving_html
    assert "Chưa có mẻ nấu khả dụng." in serving_html
    assert f'href="{reverse("serving_list")}"' in serving_html

    lot = LotFactory(product="Thịt bò", quantity=5, unit="kg")
    batch = BatchFactory(dish="Phở bò", prepared_at=datetime(2026, 6, 10, 4, 30, tzinfo=UTC))

    batch_html = client.get(reverse("batch_new")).content.decode()
    assert f"5 kg · {lot.delivery.supplier}" in batch_html
    assert "Chưa có lô hàng khả dụng." not in batch_html

    serving_html = client.get(reverse("serving_new")).content.decode()
    assert f"{batch} · 10/06 11:30" in serving_html
    assert "Chưa có mẻ nấu khả dụng." not in serving_html


def test_forms_cap_choice_lists_to_the_newest_rows(client_for, manager, monkeypatch):
    from kitchentrace.web import forms

    monkeypatch.setattr(forms, "CHOICES", 2)
    lots = [LotFactory() for _ in range(3)]
    batches = [BatchFactory(lots=[lots[0]]) for _ in range(3)]
    servings = [ServingFactory(batches=[batches[0]]) for _ in range(3)]
    incident = Incident.objects.create(
        title="Sự cố", description="Mô tả", reported_by=manager, reported_at=timezone.now()
    )
    client = client_for(manager)

    batch_html = client.get(reverse("batch_new")).content.decode()
    assert not _offers(batch_html, "lots", lots[0].pk)
    assert _offers(batch_html, "lots", lots[2].pk)

    serving_html = client.get(reverse("serving_new")).content.decode()
    assert not _offers(serving_html, "batches", batches[0].pk)
    assert _offers(serving_html, "batches", batches[2].pk)

    incident_html = client.get(reverse("incident_new")).content.decode()
    assert f'value="{servings[0].pk}"' not in incident_html
    assert f'value="{servings[2].pk}"' in incident_html

    detail_html = client.get(reverse("incident_detail", args=[incident.pk])).content.decode()
    assert f'value="{lots[0].pk}"' not in detail_html
    assert f'value="{lots[2].pk}"' in detail_html


def test_acting_on_a_closed_incident_shows_the_rule_error(client_for, manager):
    closed = Incident.objects.create(
        title="Sự cố",
        description="Mô tả",
        reported_by=manager,
        reported_at=timezone.now(),
        closed_by=manager,
        closed_at=timezone.now(),
        conclusion="Xong",
    )
    client = client_for(manager)
    hold_res = _post(client, "hold_new", {"lot": LotFactory().pk}, closed.pk)
    assert hold_res.status_code == 200
    assert "Sự cố đã đóng." in hold_res.content.decode()
    close_res = _post(client, "incident_close", {"conclusion": "Lần hai"}, closed.pk)
    assert close_res.status_code == 200
    assert "Sự cố đã đóng." in close_res.content.decode()


def test_incident_form_serving_option_shows_headcount_and_dishes(client_for, staff):
    batch = BatchFactory(dish="Thịt kho")
    ServingFactory(location=LocationFactory(name="Nhà ăn A"), headcount=80, batches=[batch])
    html = client_for(staff).get(reverse("incident_new")).content.decode()
    assert "Nhà ăn A" in html
    assert "80 suất" in html
    assert "Thịt kho" in html
    assert "không bắt buộc" in html
    assert "- Không gắn buổi phục vụ -" in html
    assert "Ví dụ: Món thịt kho có mùi lạ ở Nhà ăn A" in html
    assert "Nêu biểu hiện, thời điểm phát hiện" in html


def test_hold_form_collapses_with_trace_and_hints_when_no_lots(client_for, manager):
    client = client_for(manager)
    no_serving = Incident.objects.create(
        title="Không buổi phục vụ",
        description="Mô tả",
        reported_by=manager,
        reported_at=timezone.now(),
    )
    html = client.get(reverse("incident_detail", args=[no_serving.pk])).content.decode()
    assert "Không còn lô hàng khả dụng để giữ." in html
    assert '<summary class="btn secondary">Giữ một lô</summary>' in html
    assert '<summary class="btn secondary">Đóng sự cố</summary>' in html
    assert '<details class="panel" open>' in html

    with_serving = Incident.objects.create(
        title="Có buổi phục vụ",
        description="Mô tả",
        serving=ServingFactory(),
        reported_by=manager,
        reported_at=timezone.now(),
    )
    traced_html = client.get(reverse("incident_detail", args=[with_serving.pk])).content.decode()
    assert '<summary class="btn secondary">Giữ lô khác</summary>' in traced_html
    assert '<details class="panel" open>' not in traced_html


def test_incident_form_accepts_older_serving_on_submit(client_for, staff, monkeypatch):
    from kitchentrace.web import forms

    monkeypatch.setattr(forms, "CHOICES", 1)
    older = ServingFactory()
    ServingFactory()
    res = _post(
        client_for(staff),
        "incident_new",
        {"title": "Mùi lạ", "description": "Phát hiện ở khay cơm", "serving": older.pk},
    )
    assert res.status_code == 302
    assert Incident.objects.get().serving_id == older.pk


def test_batch_and_serving_forms_accept_older_choices_on_submit(client_for, staff, monkeypatch):
    from kitchentrace.web import forms

    monkeypatch.setattr(forms, "CHOICES", 1)
    older_lot = LotFactory()
    LotFactory()
    client = client_for(staff)
    batch_res = _post(
        client, "batch_new", {"dish": "Cơm", "prepared_at": STAMP, "lots": [older_lot.pk]}
    )
    assert batch_res.status_code == 302
    older_batch = Batch.objects.get(dish="Cơm")
    BatchFactory(lots=[older_lot])
    serving_res = _post(
        client,
        "serving_new",
        {
            "location": LocationFactory().pk,
            "served_at": STAMP,
            "headcount": 20,
            "batches": [older_batch.pk],
        },
    )
    assert serving_res.status_code == 302
    assert Serving.objects.get(headcount=20).batches.get() == older_batch


def test_failed_incident_and_hold_submits_keep_choice_lists_capped(
    client_for, manager, monkeypatch
):
    from kitchentrace.web import forms

    monkeypatch.setattr(forms, "CHOICES", 1)
    older_serving = ServingFactory()
    newest_serving = ServingFactory()
    older_lot = LotFactory()
    newest_lot = LotFactory()
    incident = Incident.objects.create(
        title="Sự cố", description="Mô tả", reported_by=manager, reported_at=timezone.now()
    )
    client = client_for(manager)

    inc_html = _post(
        client, "incident_new", {"title": "Thiếu mô tả", "description": "", "serving": ""}
    ).content.decode()
    assert f'value="{newest_serving.pk}"' in inc_html
    assert f'value="{older_serving.pk}"' not in inc_html

    hold_html = _post(client, "hold_new", {"lot": ""}, incident.pk).content.decode()
    assert f'value="{newest_lot.pk}"' in hold_html
    assert f'value="{older_lot.pk}"' not in hold_html


def test_incident_new_uses_clear_submit_and_redirects_investigator_to_detail(client_for, manager):
    client = client_for(manager)
    html = client.get(reverse("incident_new")).content.decode()
    assert '<button class="btn" type="submit">Báo sự cố</button>' in html
    res = _post(
        client, "incident_new", {"title": "Nghi hỏng", "description": "Có mùi", "serving": ""}
    )
    incident = Incident.objects.get()
    assert res.status_code == 302
    assert res.url == reverse("incident_detail", args=[incident.pk])


def test_trace_lot_lists_incidents_from_holds_and_servings(client_for, manager):
    lot = LotFactory(product="Thịt heo")
    batch = BatchFactory(lots=[lot])
    serving = ServingFactory(batches=[batch])
    by_serving = Incident.objects.create(
        title="Đau bụng sau bữa trưa",
        description="Mô tả",
        serving=serving,
        reported_by=manager,
        reported_at=timezone.now(),
    )
    by_hold = Incident.objects.create(
        title="Kiểm tra kho",
        description="Mô tả",
        reported_by=manager,
        reported_at=timezone.now(),
    )
    other = Incident.objects.create(
        title="Sự cố không liên quan",
        description="Mô tả",
        reported_by=manager,
        reported_at=timezone.now(),
    )
    client = client_for(manager)
    _post(client, "hold_new", {"lot": lot.pk}, by_hold.pk)
    html = client.get(reverse("trace_lot", args=[lot.pk])).content.decode()
    assert reverse("incident_detail", args=[by_serving.pk]) in html
    assert by_serving.title in html
    assert reverse("incident_detail", args=[by_hold.pk]) in html
    assert by_hold.title in html
    assert other.title not in html
