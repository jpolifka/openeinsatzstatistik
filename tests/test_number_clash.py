# -*- coding: utf-8 -*-
"""Zwei verschiedene Einsätze einer Wehr mit derselben Berichtsnummer (das BKS zählt Haupt- und Nebenberichte getrennt)."""
from conftest import make_tenant
from test_numbering import _accept, _read
from test_report import FULL as BASE

MAIN = "Hauptbericht 4711\nDatensatz: 900\n" + BASE                               # Nr. 17/25
SECONDARY = "Nebenbericht 4712\nDatensatz: 901\n" + BASE.replace("12.03.25", "20.03.25")


def test_other_incident_with_same_number_is_neither_matched_nor_rejected(make_client, monkeypatch):
    make_tenant("wehr-a1")
    client = make_client()
    first = _accept(client, _read(client, monkeypatch, SECONDARY, name="a.pdf"))
    assert first["number"] == 17
    data = _read(client, monkeypatch, MAIN, name="b.pdf")
    assert data["reports"][0]["existing"] is None                 # anderer Stammdatensatz und Bericht: kein Treffer über die Nr.
    assert data["reports"][0]["number"] is None                   # die Vorschau zeigt, was gespeichert wird
    saved = client.post("/api/reports/accept", json={"token": data["token"], "filename": "b.pdf", "fields": {
        "number": 17}})
    assert saved.status_code == 200
    saved = saved.json()
    assert saved["number"] is None                                # belegt: bleibt leer, die App erfindet keine
    assert [w for w in saved["warnings"] if "17/25 ist schon" in w] == [
        "Einsatzbericht-Nr. 17/25 ist schon für einen anderen Einsatz vergeben – bleibt leer"]


def test_user_chosen_clashing_number_is_still_rejected(make_client, monkeypatch):
    make_tenant("wehr-a1")
    client = make_client()
    _accept(client, _read(client, monkeypatch, SECONDARY, name="a.pdf"))
    data = _read(client, monkeypatch, MAIN, name="b.pdf")
    # Die Nr. des Berichts ist 17; von Hand auf eine vergebene Nr. geändert bleibt es ein Fehler
    other = _accept(client, _read(client, monkeypatch, MAIN.replace("17/25", "5/25").replace("4711", "4799")
                                  .replace("Datensatz: 900", "Datensatz: 905"), name="c.pdf"))
    assert other["number"] == 5
    rejected = client.post("/api/reports/accept", json={"token": data["token"], "filename": "b.pdf",
                                                         "fields": {"number": 5}})
    assert rejected.status_code == 409
