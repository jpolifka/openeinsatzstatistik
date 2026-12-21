# -*- coding: utf-8 -*-
"""Einsatznummern je Wehr (nur aus dem Bericht) und Freigabe des Bedarfsplans."""
from app import pdf_report

import pytest

from app import db, store, tenancy
from conftest import grant, login, make_tenant
from test_report import FULL, LEFT


def _incident(con, number, start):
    return store.create_incident(con, {"number": number, "started_at": start, "keyword": "B1"}, source="pdf")


def _read(client, monkeypatch, text, name="bericht.pdf"):
    monkeypatch.setattr(pdf_report, "extract_text", lambda path: (text, LEFT if "17/25" in text else "", ""))
    return client.post("/api/reports", files=[("pdfs", (name, b"x", "application/pdf"))]).json()


def _accept(client, data, **fields):
    return client.post("/api/reports/accept", json={"token": data["token"], "filename": data["reports"][0]["filename"],
                                                     "fields": fields}).json()


def _report(ident, number, day):
    """Bericht mit eigener Kennung im BKS-Portal; number=None: ohne erkennbare Einsatzbericht-Nr."""
    text = FULL.replace("12.03.25", day).replace("Einsatzbericht-Nr.: 17/25\n",
                                                 f"Einsatzbericht-Nr.: {number}/25\n" if number else "")
    return f"Hauptbericht {4700 + ident}\nDatensatz: {900 + ident}\n" + text


def test_unreadable_number_stays_empty_and_shifts_nothing(make_client, monkeypatch):
    """Der zuerst eingelesene Bericht ohne Nr. darf den folgenden keine Nummern wegnehmen."""
    make_tenant("wehr-a1")
    client = make_client()
    data = _read(client, monkeypatch, _report(4, None, "04.03.25"))
    assert data["reports"][0]["number"] is None
    assert "Einsatzbericht-Nr. nicht erkannt" in data["reports"][0]["warnings"]
    assert _accept(client, data)["number"] is None
    assert _accept(client, _read(client, monkeypatch, _report(5, None, "08.03.25")))["number"] is None   # mehrere ohne Nr.
    saved = [_accept(client, _read(client, monkeypatch, _report(n, n, f"0{n + 4}.03.25")))["number"] for n in (1, 2, 3)]
    assert saved == [1, 2, 3]


def test_number_can_be_entered_in_the_preview_and_survives_reading_again(make_client, monkeypatch):
    make_tenant("wehr-a1")
    client = make_client()
    text = _report(4, None, "04.03.25")
    saved = _accept(client, _read(client, monkeypatch, text))
    edited = client.put(f"/api/incidents/{saved['id']}", json={"revision": saved["revision"], "number": 4}).json()
    assert edited["number"] == 4
    again = _read(client, monkeypatch, text)["reports"][0]
    assert again["number"] == 4 and not [d for d in again["existing"]["differences"] if d["field"] == "Nr."]
    # Liefert ein neuer Bericht eine andere Nr., bleibt die von Hand eingetragene
    other = _read(client, monkeypatch, _report(4, 8, "04.03.25"))["reports"][0]
    assert other["number"] == 4 and other["existing"]


def test_report_without_ids_is_matched_by_start_and_keyword(make_client, monkeypatch):
    make_tenant("wehr-a1")
    client = make_client()
    without = FULL.replace("Einsatzbericht-Nr.: 17/25\n", "")
    saved = _accept(client, _read(client, monkeypatch, without))
    again = _read(client, monkeypatch, without)["reports"][0]
    assert again["existing"]["id"] == saved["id"]                     # kein zweiter Einsatz
    with_number = _read(client, monkeypatch, FULL)["reports"][0]      # später mit Nr. gelesen
    assert with_number["existing"]["id"] == saved["id"] and with_number["number"] == 17


def test_number_taken_by_another_incident_keeps_the_recorded_one_when_updating(make_client, monkeypatch):
    make_tenant("wehr-a1")
    client = make_client()
    _accept(client, _read(client, monkeypatch, _report(1, 1, "01.03.25")))
    second = _report(2, 2, "02.03.25")
    _accept(client, _read(client, monkeypatch, second))
    data = _read(client, monkeypatch, _report(2, 1, "02.03.25"))      # derselbe Bericht, jetzt mit Nr. 1
    report_ = data["reports"][0]
    assert report_["number"] == 2 and any("1/25 ist schon" in w for w in report_["warnings"])
    saved = client.post("/api/reports/accept", json={
        "token": data["token"], "filename": report_["filename"], "replace": True,
        "revision": report_["existing"]["revision"], "fields": {"number": 1}}).json()
    assert saved["number"] == 2


@pytest.fixture
def roles(make_client):
    _, tenant_id = make_tenant("wehr-a1")
    grant("lead@example.org", "lead", tenant_id)
    grant("viewer@example.org", "viewer", tenant_id)
    with db.connection(tenancy.tenant_path("wehr-a1")) as con:
        _incident(con, 1, "2025-03-12T10:00:00")
    return make_client(login=True)


def test_response_plan_needs_release(roles):
    viewer = login(roles, "viewer@example.org")
    data = viewer.get("/api/evaluation?year=2025").json()
    assert data["response_plan"] is None and data["response_plan_public"] is False
    assert data["timing"] is None                      # Zeiten und Kräfte folgen der Freigabe des Plans
    assert data["workload"]["total"] == 1 and data["coverage"]["total"] == 1
    assert viewer.put("/api/admin/wehr-a1/response-plan", json={"public": True}).status_code == 403
    lead = login(roles, "lead@example.org")
    assert lead.get("/api/evaluation?year=2025").json()["response_plan"] is not None
    assert lead.put("/api/admin/wehr-a1/response-plan", json={"public": True}).status_code == 200
    viewer = login(roles, "viewer@example.org")
    data = viewer.get("/api/evaluation?year=2025").json()
    assert data["response_plan"] is not None and data["response_plan_public"] is True
    assert data["timing"]["total"] == 1
    assert viewer.get("/api/config").json()["response_plan_public"] is True
