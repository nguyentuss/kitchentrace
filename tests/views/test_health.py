from unittest import mock

import pytest
from django.db import InterfaceError, OperationalError
from django.test import override_settings


@pytest.mark.django_db
def test_healthz_is_200_for_any_host(client):
    response = client.get("/healthz", HTTP_HOST="10.0.0.5")
    assert response.status_code == 200
    assert response.content == b"ok"


@pytest.mark.parametrize("error", [OperationalError("down"), InterfaceError("closed")])
def test_healthz_is_503_without_database(client, error):
    with mock.patch("kitchentrace.web.middleware.connection") as connection:
        connection.cursor.side_effect = error
        response = client.get("/healthz")
    assert response.status_code == 503


@pytest.mark.django_db
@override_settings(SECURE_SSL_REDIRECT=True)
def test_healthz_needs_no_login_and_no_redirect(client):
    response = client.get("/healthz")
    assert response.status_code == 200
