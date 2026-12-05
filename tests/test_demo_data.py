# -*- coding: utf-8 -*-
"""Demo-Daten (app/demo_data.py): jede Auswertung und jedes Feature hat passende Einsätze."""
import datetime as dt
import os

import pytest

from app import db, demo, demo_data, domain, metrics, store, tenancy, trainings

TODAY = dt.date(2026, 12, 1)
DOCS = os.path.join(os.path.dirname(__file__), "..", "docs", "demo_testfaelle.md")


@pytest.fixture
def seeded(data_dir):
    demo.seed()
    assert demo_data.seed_data(TODAY) is True
    with tenancy.central() as con:
        vg_id = con.execute("SELECT id FROM vg").fetchone()[0]
        layer = tenancy.load_vg_layer(con, vg_id)
    return vg_id, layer


def evaluated(layer, slug, year):
    with db.connection(tenancy.tenant_path(slug)) as con:
        cfg = tenancy.load_config(con, slug, layer)
        return cfg, metrics.evaluate(store.load_incidents(con, year), cfg)


def test_seed_is_repeatable_and_needs_the_demo_vg(seeded, data_dir):
    assert demo_data.seed_data(TODAY) is False
    assert demo.seed() is False


def test_seed_without_demo_vg_fails(data_dir):
    with pytest.raises(RuntimeError):
        demo_data.seed_data(TODAY)


def test_every_evaluation_has_matching_incidents(seeded):
    _, layer = seeded
    cfg, ev = evaluated(layer, "musterstadt", 2026)
    previous_cfg, previous = evaluated(layer, "musterstadt", 2025)
    assert len(ev) > 100 and len(previous) > 100
    stats = metrics.statistics(ev, 2026, cfg, [i for i, _ in previous], today=TODAY)
    assert {c["code"] for c in stats["categories"] if c["count"]} >= set("HBWGS") - {"W", "G", "S"} | {"H", "B"}
    assert stats["fire_alarm_systems"] and stats["fire_watches"] and stats["previous_total"] == len(previous)
    assert all(m["count"] for m in stats["months"][:10])                      # alle Monate bis heute gefüllt
    assert {a["name"] for a in stats["areas"] if a["count"]} == {"Musterstadt", "Nebenhausen", domain.OTHER_AREA}
    plan = metrics.response_plan(ev, cfg.default_limit, cfg)
    assert plan["total"]["late"] and plan["total"]["on_time"] and plan["without_times"]
    assert all(w["count"] for w in plan["windows"])                          # alle vier Zeitfenster
    assert any(i["aborted"] for i in plan["total"]["incidents"])             # Abbruch gilt als rechtzeitig
    aborts = metrics.aborts(ev)
    assert [k["count"] > 0 for k in aborts["kinds"]] == [True] * 4           # alle Gruppen der Abbruchgründe
    systems = metrics.alarm_systems(ev)
    assert any(r["known"] and r["false_alarms"] for r in systems["rows"]) and any(not r["known"] for r in systems["rows"])
    usage = metrics.vehicle_usage(ev, cfg)["rows"]
    assert sum(r["standby"] for r in usage) and any(r["drove"] < r["alerted"] for r in usage)
    assert sum(r["unknown"] for r in metrics.vehicle_usage(previous, previous_cfg)["rows"])      # Altdaten (T26)
    resp = metrics.respiratory(previous)
    assert resp["persons"] and resp["known"] < resp["total"] and resp["carriers"]
    fire = metrics.fire_course(ev)
    assert fire["to_control"]["valid"] and fire["to_out"]["valid"] and fire["tactics"] and fire["fire_watches"]
    assert fire["to_control"]["valid"] < fire["total"]                        # Brand ohne Zeitangaben zählt in der Abdeckung
    cas = metrics.casualties(ev)
    assert all(f["incidents"] for f in cas["fields"].values()) and cas["fields"]["injured"]["reported"] < cas["total"]
    overlap = metrics.overlaps(ev)
    work = metrics.workload(ev, overlap)
    assert overlap["incidents_with_overlap"] and work["long"]["count"] and work["night"]["count"] and work["weekend"]["count"]
    assert work["duration"]["valid"] < work["total"]                          # Einsatz ohne Ende
    timing = metrics.timing(ev, cfg)
    assert timing["travel"]["valid"] and any(b["crew"] for b in timing["build_up"]) and len(timing["by_area"]) == 3
    coverage = {r["key"]: r["valid"] for r in metrics.coverage(ev)["rows"]}
    assert all(0 < v < len(ev) for k, v in coverage.items() if k in ("duration", "arrival", "attendance", "leader"))
    attendance = metrics.attendance_overview(ev)
    assert attendance["functions"] and any(m["agt_incidents"] for m in attendance["members"])
    assert previous_cfg.unit_marker == cfg.unit_marker


def test_test_cases_exist_with_their_label(seeded):
    keys = {key for key, _ in demo_data.catalog(TODAY)}
    found = set()
    for slug in ("musterstadt", "nebenhausen"):
        with db.connection(tenancy.tenant_path(slug)) as con:
            for row in con.execute("SELECT filename FROM incident WHERE filename LIKE 'Testfall-%'"):
                found.add(row["filename"].split("_")[0].removeprefix("Testfall-"))
    missing_report = keys - found
    assert missing_report <= {"S02"}                                          # S02: Bericht der anderen Wehr fehlt bewusst
    if os.path.exists(DOCS):                                                  # im Test-Image fehlt docs/
        with open(DOCS, encoding="utf-8") as f:
            text = f.read()
        assert all(f"| {key} |" in text for key in keys)


def test_cross_unit_records_show_findings_and_fees(seeded):
    from app import fees, records
    vg_id, _ = seeded
    tenants = tenancy.vg_tenants(vg_id)
    with tenancy.central() as con:
        kinds = {}
        for item in records.protocol(con, vg_id, 2026, tenants):
            for f in item["findings"]:
                kinds.setdefault(f["kind"], set()).add(item["record"]["bks_record_id"])
        assert {"missing", "vehicle", "keyword", "unedited"} <= set(kinds)
        assert con.execute("SELECT COUNT(*) FROM notice").fetchone()[0] == 3
        capped = fees.calculate(con, vg_id, "20268006", tenants)
        assert capped["bma_cap"] and capped["total"] == 450.0
        assert fees.calculate(con, vg_id, "20268007", tenants)["fire_watch"]
    with db.connection(tenancy.tenant_path("nebenhausen")) as con:
        assert store.pending_reports(con)                                      # weitergegebener Bericht liegt bereit


def test_trainings_atemschutz_and_demo_user(seeded):
    _, layer = seeded
    with db.connection(tenancy.tenant_path("musterstadt")) as con:
        year = trainings.load(con, year=2026)
        assert any(t["csa_load"] for t in year) and any(t["category"] == "Atemschutz" for t in year)
        assert any(t["checkin_pin"] for t in trainings.load(con, year=2026, with_checkin=True))
        assert any(t["checkins"] for t in trainings.load(con, year=2026, with_checkin=True))
        csa = trainings.csa_status(con, 2026)
        assert any(p["done"] for p in csa) and any(not p["done"] for p in csa)
        assert con.execute("SELECT COUNT(*) FROM member WHERE active = 0").fetchone()[0] == 2
        kinds = {r[0] for r in con.execute("SELECT DISTINCT kind FROM agt_entry")}
        assert kinds == {"einsatz", "uebung_einsatz", "uebung", "strecke"}
        assert con.execute("SELECT COUNT(*) FROM agt_entry WHERE entered_by IS NOT NULL").fetchone()[0]     # Formblatt der Wehrführung
        assert con.execute("SELECT COUNT(*) FROM agt_entry WHERE reference IS NOT NULL AND device IS NOT NULL").fetchone()[0]
        files = con.execute("SELECT COUNT(*) FROM agt_medical_file").fetchone()[0]
        assert 0 < files < con.execute("SELECT COUNT(*) FROM agt_medical").fetchone()[0]                    # auch Altbestand ohne PDF
        assert con.execute("SELECT COUNT(*) FROM agt_medical m WHERE confirmed_by IS NULL AND EXISTS "
                           "(SELECT 1 FROM agt_medical_file f WHERE f.medical_id = m.id)").fetchone()[0]    # wartet auf Bestätigung
        assert con.execute("SELECT COUNT(*) FROM agt_entry WHERE external = 1").fetchone()[0]
        assert con.execute("SELECT COUNT(*) FROM agt_medical").fetchone()[0] >= 8
        signed = con.execute("SELECT COUNT(*) FROM agt_cosign c JOIN agt_entry e ON e.id = c.entry_id "
                             "WHERE e.revision != c.revision").fetchone()[0]
        assert signed                                                          # veraltete Abzeichnung
        assert con.execute("SELECT COUNT(*) FROM agt_entry e WHERE NOT EXISTS (SELECT 1 FROM agt_cosign c WHERE "
                           "c.entry_id = e.id)").fetchone()[0]
    access = tenancy.access_for(demo_data.DEMO_EMAIL, "t:musterstadt")
    assert {"agt.own", "agt.evaluate"} <= set(access.selected.permissions)
    # Übungen fließen nie in die Einsatzauswertung ein (nur die Einsätze zählen)
    with db.connection(tenancy.tenant_path("musterstadt")) as con:
        assert con.execute("SELECT COUNT(*) FROM incident WHERE keyword = '' OR description LIKE '%Übung%'").fetchone()[0] == 0


@pytest.mark.parametrize("today", [dt.date(2027, 1, 3), dt.date(2026, 3, 2), dt.date(2026, 12, 31)])
def test_seed_works_on_any_day_of_the_year(data_dir, today):
    demo.seed()
    assert demo_data.seed_data(today)
    with db.connection(tenancy.tenant_path("musterstadt")) as con:
        assert con.execute("SELECT COUNT(*) FROM incident").fetchone()[0] > 100
        assert con.execute("SELECT MAX(started_at) FROM incident").fetchone()[0] < f"{today.isoformat()}T23:59:59"
