# -*- coding: utf-8 -*-
"""Fehler aus dem Testimport einer VG (Fahrzeugzeilen, Einsatzbeginn/-ende, Stichworte, doppelte Personen, Abgleich)."""
import datetime as dt

import pytest

from app import report
from app.bks_common import _parse_keyword
from conftest import CFG
from test_report import FULL, LEFT, PEOPLE, read


def _vehicle_names(r):
    return [v["name"] for v in r["vehicles"]]


@pytest.mark.parametrize("written", ["02/45-01", "fL NR#.MUS 02/45-01", "FL NR MUS 02/45/01", "FL NR#.MUS 02/45-01"])
def test_vehicle_row_with_deviating_name_is_the_own_vehicle(written):
    """Von Hand erfasste Berichte nennen das Fahrzeug ohne Präfix, klein geschrieben oder ohne „#“/„.“."""
    r = read(FULL.replace("FL NR#.MUS 02/45-01 0 / 1", f"{written} 0 / 1", 1))
    assert "FL NR#.MUS 02/45-01" in _vehicle_names(r)
    assert "02/45" in r["slots"]
    assert r["slots"]["02/45"]["departed"] == dt.datetime(2025, 3, 12, 10, 12, 4)


def test_vehicle_rows_of_a_report_with_only_bare_names_give_times():
    """Alle Fahrzeuge ohne Präfix und mit Fußnotenziffer an den Zeiten: Beginn und Ende kommen aus den Fahrzeugen."""
    vehicles = """Fahrzeuge Stärke Alarmiert Ausrücken
02/45-01 1 / 0 / 1 / 2 / 0 02.03.25 09:30:002 02.03.25 09:30:002 02.03.25 09:35:002 Ja 02.03.25 11:00:002 02.03.25 11:00:00
"""
    r = read(LEFT + "Einsatzleiter: Max Muster\n" + vehicles + PEOPLE)
    assert r["started_at"] == dt.datetime(2025, 3, 2, 9, 30)
    assert r["ended_at"] == dt.datetime(2025, 3, 2, 11, 0)
    assert "Einsatzende nicht ermittelbar" not in r["warnings"]


def test_start_falls_back_to_departure_when_own_vehicles_have_no_alarm_time():
    """Fehlt die Alarmzeit der Fahrzeuge, darf der Beginn nicht nach deren Ausrücken liegen."""
    vehicles = """Fahrzeuge Stärke Alarmiert Ausrücken
FL NR#.MUS 02/45-01 0 / 1 / 1 / 2 / 0 - 12.03.25 19:31:56 12.03.25 19:34:37 Ja 12.03.25 20:28:26 12.03.25 20:28:26
"""
    left = LEFT + "Zeitpunkt der Alarmierung der ersten Einheit: 12.03.2025 20:37\n"
    r = read(left + "Einsatzleiter: Max Muster\n" + vehicles + PEOPLE, left)
    assert r["started_at"] == dt.datetime(2025, 3, 12, 19, 31, 56)
    assert r["ended_at"] == dt.datetime(2025, 3, 12, 20, 28, 26)
    assert not any("liegt vor Einsatzbeginn" in w for w in r["warnings"])


def test_end_before_start_is_dropped_with_a_warning():
    """Datumsfehler im Bericht: kein harter Fehler beim Übernehmen, das Ende muss von Hand eingetragen werden."""
    vehicles = """Fahrzeuge Stärke Alarmiert Ausrücken
FL NR#.MUS 02/45-01 0 / 1 / 1 / 2 / 0 25.06.26 16:29:00 25.06.26 16:35:00 25.06.26 16:40:00 Ja 15.06.26 17:44:00 15.06.26 17:44:00
"""
    r = read(LEFT + "Einsatzleiter: Max Muster\n" + vehicles + PEOPLE)
    assert r["started_at"] == dt.datetime(2026, 6, 25, 16, 29)
    assert r["ended_at"] is None
    assert any("Einsatzende liegt vor Einsatzbeginn" in w for w in r["warnings"])


@pytest.mark.parametrize("text, expected", [
    ("D 01.02", ("D1", "02")),      # Leerzeichen zwischen Buchstabe und Stufe
    ("D 1.02", ("D1", "02")),
    ("B1", ("B1", "")),             # Grundstufe ohne Unterstufe
    ("H1 Alarmierung durch: Leitstelle", ("H1", "")),
    ("W1", ("W1", "")),
])
def test_keyword_variants(text, expected):
    warnings = {"warnings": []}
    assert _parse_keyword(text, warnings) == expected
    assert not warnings["warnings"]


def test_free_text_keyword_is_still_reported():
    warnings = {"warnings": []}
    assert _parse_keyword("Absicherung Karnevalsumzug", warnings)[1] == ""
    assert warnings["warnings"]


def test_person_listed_twice_is_merged_with_a_hint():
    people = PEOPLE.replace("Probe Otto 12.03.25",
                            "Muster Max FL NR#.MUS 02/45-01 12.03.25 10:09 12.03.25 10:48 Angriffstruppmann ja 12\n"
                            "Probe Otto 12.03.25")
    r = read(FULL.replace(PEOPLE, people))
    muster = [p for p in r["people"] if p["last_name"] == "Muster"]
    assert len(muster) == 1
    assert "Einheitsführer" in muster[0]["role"] and "Angriffstruppmann" in muster[0]["role"]
    assert muster[0]["agt"] and muster[0]["agt_min"] == 12
    assert any("mehrfach" in w for w in r["warnings"])
    assert r["unit_leader"] == "M. Muster"
    assert not any("mehrfach" in w for w in read()["warnings"])


def test_description_without_reported_text_has_no_leading_space():
    left = LEFT.replace("Meldebild: Zimmerbrand\n", "").replace("Einsatzstelle - Objekt: WH Musterhaus\n", "")
    r = read(FULL.replace(LEFT, left), left)
    assert r["description"] == "/ Musterweg 4"


def test_keyword_comparison_ignores_case_stored_by_the_app():
    """Freitext-Stichworte speichert die App in Großbuchstaben; das ist keine Abweichung zum Bericht."""
    stored = {"keyword": "ABSICHERUNG KARNEVALSUMZUG", "vehicles": {}, "people": []}
    incoming = {"keyword": "Absicherung Karnevalsumzug", "vehicles": {}, "people": []}
    assert report.differences(stored, incoming, CFG) == []
    incoming["keyword"] = "Zugsicherung"
    assert [d["field"] for d in report.differences(stored, incoming, CFG)] == ["Stichwort"]


def test_vehicle_names_are_normalized_per_unit_on_the_worker_path(monkeypatch):
    """Der Arbeitsprozess liest ohne Wissen über die Wehr (Präfix leer); die Schreibweise gleicht erst report.parser an."""
    from app import report as report_module
    from app.pdf_report import parse_report
    text = FULL.replace("FL NR#.MUS 02/45-01 0 / 1", "02/45-01 0 / 1", 1)
    monkeypatch.setattr(report_module.parser_worker, "read",
                        lambda kind, args: parse_report(text, LEFT, "", args[1], ""))
    r = report_module.read(report_module.parser("x.pdf", "17-25_B2_Test.pdf"), CFG)
    assert "FL NR#.MUS 02/45-01" in _vehicle_names(r) and "02/45" in r["slots"]
    assert r["started_at"] == dt.datetime(2025, 3, 12, 10, 8, 30)
