# -*- coding: utf-8 -*-
"""Einmalige Korrektur früher von der App vergebener Einsatz-Nr. beim Start."""
import dataclasses
import json

from app import db, store, tenancy
from conftest import CFG, make_tenant

MISSING = "Einsatzbericht-Nr. fehlt – nächste freie Nr. {} vergeben"
TAKEN = "Einsatzbericht-Nr. {}/25 ist schon für einen anderen Einsatz vergeben – nächste freie Nr. {} vergeben"


def _add(slug, number, day, warnings=(), source="pdf", filename="bericht.pdf", report_id=None, number_text=None,
         manual=()):
    with db.connection(tenancy.tenant_path(slug)) as con:
        incident = store.create_incident(con, {"number": number, "started_at": f"2025-03-{day:02d}T10:00:00",
                                               "keyword": "B1", "bks_report_id": report_id},
                                         source=source, filename=filename, warnings=warnings)
        con.execute("UPDATE incident SET manual_fields = ? WHERE id = ?", (json.dumps(list(manual)), incident))
    if number_text is not None:
        with tenancy.central() as con:
            tenant_id = con.execute("SELECT id FROM tenant WHERE slug = ?", (slug,)).fetchone()[0]
            con.execute("INSERT INTO record_report (bks_report_id, tenant_id, number_text) VALUES (?, ?, ?)",
                        (report_id, tenant_id, number_text))
    return incident


def _rows(slug):
    with db.connection(tenancy.tenant_path(slug)) as con:
        return {r["id"]: dict(r) for r in con.execute("SELECT id, number, warnings, revision FROM incident")}


def test_invented_numbers_are_replaced_by_the_report_numbers(data_dir):
    make_tenant("wehr-a1")
    unread = _add("wehr-a1", 1, 4, [MISSING.format(1), "Anwesenheitsliste leer"])
    first = _add("wehr-a1", 2, 5, [TAKEN.format(1, 2)])
    second = _add("wehr-a1", 3, 6, [TAKEN.format(2, 3)])
    by_hand = _add("wehr-a1", 4, 7, [MISSING.format(4)], manual=["number"])
    corrected = _add("wehr-a1", 9, 8, report_id="77", number_text="8/25")     # in der Vorschau geändert
    tenancy.setup()
    rows = _rows("wehr-a1")
    assert [rows[i]["number"] for i in (unread, first, second, by_hand, corrected)] == [None, 1, 2, 4, 9]
    assert json.loads(rows[unread]["warnings"]) == ["Anwesenheitsliste leer", "Einsatzbericht-Nr. nicht erkannt"]
    assert json.loads(rows[first]["warnings"]) == []
    assert rows[first]["revision"] == 1 and rows[corrected]["revision"] == 0
    tenancy.setup()                                                          # zweiter Lauf ändert nichts
    assert _rows("wehr-a1") == rows


def test_numbering_by_date_is_undone(data_dir):
    by_date_vg, _ = make_tenant("wehr-a1")
    make_tenant("wehr-a2", cfg=dataclasses.replace(CFG, unit_marker="FW NR#.MUS 03"))
    with tenancy.central() as con:
        con.execute("INSERT INTO vg_setting (vg_id, key, value) VALUES (?, 'numbering', ?)",
                    (by_date_vg, json.dumps("by_date")))
    with db.connection(tenancy.tenant_path("wehr-a2")) as con:                # diese Wehr wich ab
        con.execute("INSERT INTO setting (key, value) VALUES ('numbering', ?)", (json.dumps("bks"),))
    listed = _add("wehr-a1", 1, 1, report_id="1", number_text="5/25")
    dashed = _add("wehr-a1", 2, 2, report_id="2", number_text="6-25")
    main = _add("wehr-a1", 3, 3, report_id="3", number_text="7/25")
    secondary = _add("wehr-a1", 4, 4, report_id="4", number_text="7/25")
    named = _add("wehr-a1", 6, 5, filename="08-25_B1.pdf")
    unknown = _add("wehr-a1", 7, 6, report_id="6", number_text="")
    old_clash = _add("wehr-a1", 5, 7, source="excel")
    old_free = _add("wehr-a1", 30, 8, source="excel")
    kept = _add("wehr-a2", 1, 1, report_id="9", number_text="12/25")
    tenancy.setup()
    rows = _rows("wehr-a1")
    assert [rows[i]["number"] for i in (listed, dashed, main, secondary, named, unknown, old_clash, old_free)] \
        == [5, 6, 7, None, 8, None, None, 30]
    assert "7/25 ist schon" in rows[secondary]["warnings"]
    assert "nicht erkannt" in rows[unknown]["warnings"]
    assert _rows("wehr-a2")[kept]["number"] == 1
    with tenancy.central() as con:
        assert not con.execute("SELECT 1 FROM vg_setting WHERE key = 'numbering'").fetchone()
    for slug in ("wehr-a1", "wehr-a2"):
        with db.connection(tenancy.tenant_path(slug)) as con:
            assert not con.execute("SELECT 1 FROM setting WHERE key = 'numbering'").fetchone()
    tenancy.setup()
    assert _rows("wehr-a1") == rows
