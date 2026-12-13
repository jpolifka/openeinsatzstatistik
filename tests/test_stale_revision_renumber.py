# -*- coding: utf-8 -*-
"""Nummerierung nach Datum: Das Übernehmen eines Berichts meldet die umnummerierten Einsätze mit ihrer neuen
Revision, damit die übrigen Vorschauen im selben Einlesefenster nicht an der Revision scheitern."""
import dataclasses

from app import db, tenancy
from conftest import CFG, make_tenant
from test_numbering import _accept, _incident, _read
from test_report import FULL as BASE

FULL = "Hauptbericht 4711\nDatensatz: 900\n" + BASE


def test_accept_reports_renumbered_incidents_and_stale_preview_can_be_synced(make_client, monkeypatch):
    make_tenant("wehr-a1", cfg=dataclasses.replace(CFG, numbering="by_date"))
    client = make_client()
    saved = _accept(client, _read(client, monkeypatch, FULL))                   # Einsatz vom 12.03.2025
    assert saved["renumbered"] == []
    preview = _read(client, monkeypatch, FULL)["reports"][0]                    # erneut gelesen: Aktualisierung
    assert preview["existing"]["revision"] == saved["revision"]

    # Ein früherer Bericht wird übernommen und verschiebt den erfassten Einsatz
    with db.connection(tenancy.tenant_path("wehr-a1")) as con:
        _incident(con, 99, "2025-06-01T10:00:00")                               # später: bleibt unberührt
    other = _accept(client, _read(client, monkeypatch, FULL.replace("12.03.25", "05.01.25").replace("4711", "4712")
                                  .replace("Datensatz: 900", "Datensatz: 901"), name="b.pdf"))
    assert saved["id"] in [r["id"] for r in other["renumbered"]]
    moved = next(r for r in other["renumbered"] if r["id"] == saved["id"])
    assert moved["revision"] == preview["existing"]["revision"] + 1

    # Mit der gemeldeten Revision geht die Aktualisierung durch, mit der alten nicht
    token = _read(client, monkeypatch, FULL)
    body = {"token": token["token"], "filename": token["reports"][0]["filename"], "fields": {}, "replace": True}
    assert client.post("/api/reports/accept", json={**body, "revision": preview["existing"]["revision"]}).status_code == 409
    token = _read(client, monkeypatch, FULL)
    assert client.post("/api/reports/accept", json={**body, "token": token["token"], "revision": moved["revision"]}).status_code == 200
