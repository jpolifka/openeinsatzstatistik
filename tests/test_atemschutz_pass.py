# -*- coding: utf-8 -*-
"""Atemschutzpass: Übung unter Einsatzbedingungen, Erfassen durch die Wehrführung (einzeln und per Formblatt),
G26.3 nur mit PDF und Bestätigung, Pass-Daten."""
import sqlite3

import pytest
from test_atemschutz import ENTRY, PDF, _as, _rows, _set_email, add_medical, world  # noqa: F401  (world = Fixture)

from app import atemschutz, db, tenancy

OPERATIONAL = {**ENTRY, "kind": "uebung_einsatz", "place": "Brandhaus Musterstadt", "keyword": "Heißausbildung",
               "device": "Behältergerät", "reference": "17/2025"}


def _entry(client, **fields):
    r = client.post("/api/atemschutz/me/entries", json={**OPERATIONAL, **fields})
    assert r.status_code == 200, r.text
    return r.json()


# ---------------------------------------------------------------- Migration
def test_migration_keeps_cosigns_and_allows_the_new_kind(tmp_path):
    con = db.connect(str(tmp_path / "t.db"))
    db.migrate(con, db.TENANT_MIGRATIONS[:db.TENANT_MIGRATIONS.index(db._extend_atemschutz)])    # Stand vor dem Umbau
    con.execute("INSERT INTO member (name, last_name, first_name, sort_order) VALUES ('Muster, Max', 'Muster', 'Max', 1)")
    con.execute("INSERT INTO agt_entry (member_id, kind, started_at, duration_min) VALUES (1, 'strecke', '2025-03-01T10:00', 20)")
    con.execute("INSERT INTO agt_cosign (entry_id, member_id, revision, name, email) VALUES (1, 1, 0, 'W. Führung', 'w@example.org')")
    con.commit()
    db.migrate(con)
    assert "responsible" not in {r["name"] for r in con.execute("PRAGMA table_info(agt_entry)")}
    assert con.execute("SELECT kind, device FROM agt_entry").fetchone()[:] == ("strecke", None)
    assert con.execute("SELECT name FROM agt_cosign WHERE entry_id = 1").fetchone()[0] == "W. Führung"
    con.execute("INSERT INTO agt_entry (member_id, kind, started_at, duration_min) VALUES (1, 'uebung_einsatz', '2025-04-01T10:00', 30)")
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("INSERT INTO agt_entry (member_id, kind, started_at, duration_min) VALUES (1, 'unbekannt', '2025-04-01T10:00', 30)")
    # der Cosign hängt weiter am Eintrag (Kaskade beim Löschen)
    con.execute("DELETE FROM agt_entry WHERE id = 1")
    assert con.execute("SELECT COUNT(*) FROM agt_cosign").fetchone()[0] == 0


# ---------------------------------------------------------------- Übung unter Einsatzbedingungen, Felder des Passes
def test_operational_exercise_with_pass_fields(world):
    _as(world, "anna@example.org")
    entry = _entry(world)
    assert (entry["kind"], entry["device"], entry["reference"]) == \
        ("uebung_einsatz", "Behältergerät", "17/2025")
    state = world.get("/api/atemschutz/me?year=2025").json()
    assert state["kinds"]["uebung_einsatz"] == "Übung unter Einsatzbedingungen"
    assert state["totals"]["uebung_einsatz"] == {"count": 1, "minutes": 20}
    assert "Behältergerät" in state["devices"]
    assert world.post("/api/atemschutz/me/entries", json={**OPERATIONAL, "kind": "quatsch"}).status_code == 422
    assert world.post("/api/atemschutz/me/entries", json={**OPERATIONAL, "device": "x" * 61}).status_code == 422


def test_take_over_incident_fills_the_incident_number(world):
    _as(world, "anna@example.org")
    r = world.post("/api/atemschutz/me/entries", json={"source": {"kind": "incident", "id": world.ids["incident"]},
                                                       "duration_min": 30, "device": "Langzeitgerät"})
    assert r.status_code == 200, r.text
    assert (r.json()["reference"], r.json()["device"]) == ("1/2025", "Langzeitgerät")


def test_pass_data_has_no_notes_or_pressures(world):
    _as(world, "anna@example.org")
    _entry(world, notes="geheim")
    add_medical(world, "2025-02-01", "2026-02-01")
    data = world.get("/api/atemschutz/me/pass").json()
    assert data["name"] == "Beispiel, Anna" and len(data["entries"]) == 1
    entry = data["entries"][0]
    assert "notes" not in entry and "start_bar" not in entry and "end_bar" not in entry and "geheim" not in str(data)
    assert data["medical"][0]["has_file"] is True
    _as(world, "berta@example.org")
    assert world.get("/api/atemschutz/me/pass").json()["entries"] == []        # nur die eigene Person
    _as(world, "editor@example.org")
    assert world.get("/api/atemschutz/me/pass").status_code == 403


# ---------------------------------------------------------------- Auswertung der jährlichen Übungen
def test_summary_counts_carriers_and_yearly_requirements(world):
    _as(world, "anna@example.org")
    _entry(world, kind="strecke")
    _entry(world, started_at="2025-05-01T19:00")
    _as(world, "berta@example.org")
    add_medical(world, "2025-02-01", "2026-02-01")          # Berta: G26.3 gültig, aber noch keine Übung
    _as(world, "lead@example.org")
    body = world.get("/api/atemschutz/summary?year=2025").json()
    people = {p["name"]: p for p in body["people"]}
    assert people["Beispiel, Anna"]["carrier"] and people["Muster, Berta"]["carrier"]
    assert people["Beispiel, Anna"]["kinds"]["uebung_einsatz"]["count"] == 1
    assert body["requirements"] == {"strecke": {"done": 1, "of": 2}, "uebung_einsatz": {"done": 1, "of": 2}}
    assert people["Muster, Berta"]["has_file"] and not people["Muster, Berta"]["confirmed"]
    other_year = world.get("/api/atemschutz/summary?year=2030").json()
    assert other_year["requirements"]["strecke"]["of"] == 0            # niemand mehr Geräteträger


# ---------------------------------------------------------------- Führungskräfte erfassen für andere
def test_lead_creates_edits_and_deletes_entries_for_a_person(world):
    _as(world, "lead@example.org")
    anna = world.ids["anna"]
    url = f"/api/atemschutz/people/{anna}/entries"
    created = world.post(url, json=OPERATIONAL)
    assert created.status_code == 200, created.text
    entry = created.json()
    assert entry["entered_by"] and entry["notes"] is None
    # die Person sieht den Eintrag und wer ihn erfasst hat
    _as(world, "anna@example.org")
    mine = world.get("/api/atemschutz/me?year=2025").json()["entries"]
    assert [e["id"] for e in mine] == [entry["id"]] and mine[0]["entered_by"]
    world.put(f"/api/atemschutz/me/entries/{entry['id']}", json={**OPERATIONAL, "notes": "privat", "revision": 0})
    # Wehrführung ändert: Notizen bleiben unberührt und unsichtbar
    _as(world, "lead@example.org")
    changed = world.put(f"{url}/{entry['id']}", json={**OPERATIONAL, "duration_min": 45, "revision": 1})
    assert changed.status_code == 200 and "notes" not in changed.json() and "privat" not in changed.text
    assert _rows("wehr-a1", "SELECT duration_min, notes FROM agt_entry WHERE id = ?", entry["id"])[0][:] == (45, "privat")
    assert world.put(f"{url}/{entry['id']}", json={**OPERATIONAL, "revision": 0}).status_code == 409
    assert world.put(f"{url}/{entry['id']}", json=OPERATIONAL).status_code == 428
    assert world.delete(f"{url}/{entry['id']}").status_code == 428
    assert world.delete(f"{url}/{entry['id']}?revision=2").status_code == 200
    actions = [r[0] for r in _rows("wehr-a1", "SELECT action FROM agt_audit WHERE email = 'lead@example.org' ORDER BY id")]
    assert actions == ["agt.lead.entry.create", "agt.lead.entry.update", "agt.lead.entry.delete"]
    assert [r["action"] for r in atemschutz_recent(world)][:3] == ["agt.lead.entry.delete", "agt.lead.entry.update",
                                                                   "agt.lead.entry.create"]


def atemschutz_recent(world):
    with db.connection(tenancy.tenant_path("wehr-a1")) as con:
        return atemschutz.recent_audit(con)


def test_lead_can_enter_for_a_person_without_email_but_not_for_inactive_or_unknown(world):
    with db.connection(tenancy.tenant_path("wehr-a1")) as con:
        from app import store
        carl = store.MemberDirectory(con).find_or_create("Probe", "Carl")
    _as(world, "lead@example.org")
    assert world.post(f"/api/atemschutz/people/{carl}/entries", json=OPERATIONAL).status_code == 200
    assert world.get(f"/api/atemschutz/people/{carl}/pass").json()["entries"][0]["device"] == "Behältergerät"
    assert _set_email(world, world.ids["berta"], "berta@example.org", active=False).status_code == 200
    assert world.post(f"/api/atemschutz/people/{world.ids['berta']}/entries", json=OPERATIONAL).status_code == 404
    assert world.post("/api/atemschutz/people/99999/entries", json=OPERATIONAL).status_code == 404


def test_only_evaluating_roles_may_enter_for_others(world):
    anna = world.ids["anna"]
    for email in ("editor@example.org", "anna@example.org", "vglead@example.org"):
        _as(world, email)
        for call in (lambda: world.post(f"/api/atemschutz/people/{anna}/entries", json=OPERATIONAL),
                     lambda: world.get(f"/api/atemschutz/people/{anna}/pass"),
                     lambda: add_medical(world, "2025-02-01", "2026-02-01", f"/api/atemschutz/people/{anna}/medical"),
                     lambda: world.post("/api/atemschutz/exercise", json={**_sheet(world)})):
            assert call().status_code == 403
    assert _rows("wehr-a1", "SELECT COUNT(*) FROM agt_entry")[0][0] == 0
    _as(world, "deputy@example.org")                                    # die Stellvertretung darf es wie die Wehrführung
    assert world.post(f"/api/atemschutz/people/{anna}/entries", json=OPERATIONAL).status_code == 200


def test_lead_entries_cannot_carry_notes_source_or_foreign_fields(world):
    _as(world, "lead@example.org")
    url = f"/api/atemschutz/people/{world.ids['anna']}/entries"
    assert world.post(url, json={**OPERATIONAL, "notes": "x"}).status_code == 422
    assert world.post(url, json={**OPERATIONAL, "source": {"kind": "incident", "id": 1}}).status_code == 422
    assert world.post(url, json={**OPERATIONAL, "member_id": 5}).status_code == 422


def test_lead_cannot_reach_another_wehr(world):
    _as(world, "lead@example.org")
    with db.connection(tenancy.tenant_path("wehr-b1")) as con:
        from app import store
        foreign = store.MemberDirectory(con).find_or_create("Fremd", "Frieda")
    # die ID existiert in wehr-a1 nicht: Zugriffe gelten nur in der ausgewählten Wehr
    assert world.post(f"/api/atemschutz/people/{foreign + 100}/entries", json=OPERATIONAL).status_code == 404
    assert _rows("wehr-b1", "SELECT COUNT(*) FROM agt_entry")[0][0] == 0


# ---------------------------------------------------------------- Formblatt
def _sheet(world, **fields):
    return {"kind": "uebung_einsatz", "started_at": "2025-06-10T19:00", "duration_min": 40, "place": "Brandhaus",
            "keyword": "Heißausbildung", "device": "Behältergerät",
            "member_ids": [world.ids["anna"], world.ids["berta"]], **fields}


def test_sheet_creates_one_entry_per_person_and_skips_existing(world):
    _as(world, "lead@example.org")
    done = world.post("/api/atemschutz/exercise", json=_sheet(world))
    assert done.status_code == 200, done.text
    assert sorted(done.json()["created"]) == ["Beispiel, Anna", "Muster, Berta"] and done.json()["skipped"] == []
    again = world.post("/api/atemschutz/exercise", json=_sheet(world)).json()
    assert again["created"] == [] and len(again["skipped"]) == 2
    _as(world, "berta@example.org")
    mine = world.get("/api/atemschutz/me?year=2025").json()["entries"]
    assert len(mine) == 1 and mine[0]["kind"] == "uebung_einsatz" and mine[0]["entered_by"] and mine[0]["duration_min"] == 40
    assert mine[0]["cosign"] is None


def test_sheet_can_sign_but_never_the_own_entry(world):
    # Wehrführung nimmt selbst teil: ihr Eintrag wird nicht von ihr selbst abgezeichnet
    with db.connection(tenancy.tenant_path("wehr-a1")) as con:
        from app import store
        leader = store.MemberDirectory(con).find_or_create("Führung", "Fritz")
    assert _set_email(world, leader, "lead@example.org").status_code == 200
    _as(world, "lead@example.org")
    done = world.post("/api/atemschutz/exercise", json=_sheet(world, sign=True, member_ids=[world.ids["anna"], leader]))
    assert done.status_code == 200 and len(done.json()["created"]) == 2
    signed = _rows("wehr-a1", "SELECT member_id FROM agt_cosign")
    assert [r[0] for r in signed] == [world.ids["anna"]]


def test_sheet_is_all_or_nothing_and_validates(world):
    _as(world, "lead@example.org")
    assert world.post("/api/atemschutz/exercise", json=_sheet(world, member_ids=[world.ids["anna"], 99999])).status_code == 404
    assert _rows("wehr-a1", "SELECT COUNT(*) FROM agt_entry")[0][0] == 0
    assert world.post("/api/atemschutz/exercise", json=_sheet(world, member_ids=[])).status_code == 422
    assert world.post("/api/atemschutz/exercise", json=_sheet(world, duration_min=0)).status_code == 422
    assert world.post("/api/atemschutz/exercise", json=_sheet(world, kind="nix")).status_code == 422
    assert world.post("/api/atemschutz/exercise", json=_sheet(world, member_ids=list(range(1, 300)))).status_code == 422
    assert world.post("/api/atemschutz/exercise", json={**_sheet(world), "notes": "x"}).status_code == 422
    assert world.post("/api/atemschutz/exercise", json={**_sheet(world), "external": True}).status_code == 422


# ---------------------------------------------------------------- G26.3 nur mit PDF und Bestätigung
def test_medical_needs_a_pdf(world):
    _as(world, "anna@example.org")
    url = "/api/atemschutz/me/medical"
    data = {"examined_on": "2025-02-01", "valid_until": "2026-02-01"}
    assert world.post(url, data=data).status_code == 422                                   # ohne Datei
    assert add_medical(world, "2025-02-01", "2026-02-01", content=b"kein pdf").status_code == 422
    assert add_medical(world, "2025-02-01", "2026-02-01", content=b"").status_code == 422
    big = b"%PDF-" + b"0" * atemschutz.MAX_FILE
    assert add_medical(world, "2025-02-01", "2026-02-01", content=big).status_code == 422
    assert world.post(url, json=data).status_code == 422                                   # JSON ohne Datei reicht nicht
    assert _rows("wehr-a1", "SELECT COUNT(*) FROM agt_medical")[0][0] == 0
    ok = add_medical(world, "2025-02-01", "2026-02-01", name="../../Bescheinigung ä.PDF")
    assert ok.status_code == 200
    stored = _rows("wehr-a1", "SELECT filename, size FROM agt_medical_file")[0]
    assert stored[0] == "Bescheinigung ä.PDF" and stored[1] == len(PDF)


def test_upload_limit_is_enforced_before_reading_everything(world):
    _as(world, "anna@example.org")
    huge = b"%PDF-" + b"0" * (7 * 1024 * 1024)
    assert add_medical(world, "2025-02-01", "2026-02-01", content=huge).status_code == 413


def test_own_medical_waits_for_confirmation_and_lead_confirms(world):
    _as(world, "anna@example.org")
    medical = add_medical(world, "2025-02-01", "2026-02-01").json()["medical"][0]
    assert medical["confirmed"] is None and medical["entered_by"] is None and medical["has_file"]
    anna, mid = world.ids["anna"], medical["id"]
    # eigene Datei laden: kein Protokoll
    own = world.get(f"/api/atemschutz/me/medical/{mid}/file")
    assert own.status_code == 200 and own.content == PDF and own.headers["content-type"] == "application/pdf"
    assert own.headers["content-disposition"].startswith("attachment") and own.headers["cache-control"] == "no-store"
    assert _rows("wehr-a1", "SELECT COUNT(*) FROM agt_audit WHERE action LIKE '%file.view'")[0][0] == 0
    # Person kann sich nicht selbst bestätigen, Fremde nicht dran
    assert world.post(f"/api/atemschutz/people/{anna}/medical/{mid}/confirm").status_code == 403
    _as(world, "berta@example.org")
    assert world.get(f"/api/atemschutz/me/medical/{mid}/file").status_code == 404
    # Wehrführung: Datei einsehen (protokolliert) und bestätigen
    _as(world, "lead@example.org")
    base = f"/api/atemschutz/people/{anna}/medical/{mid}"
    assert world.get(f"{base}/file").content == PDF
    assert world.post(f"{base}/confirm").status_code == 200
    person = world.get(f"/api/atemschutz/people/{anna}?year=2025").json()
    assert person["medical"][0]["confirmed"]["name"] and "geheim" not in str(person)
    actions = [r[0] for r in _rows("wehr-a1", "SELECT action FROM agt_audit WHERE email = 'lead@example.org' ORDER BY id")]
    assert actions == ["agt.lead.medical.file.view", "agt.medical.confirm", "agt.person.view"]
    # die Person sieht, wer bestätigt hat
    _as(world, "anna@example.org")
    assert world.get("/api/atemschutz/me").json()["medical"][0]["confirmed"]["name"]
    summary = {p["id"]: p for p in _as(world, "lead@example.org").get("/api/atemschutz/summary?year=2025").json()["people"]}
    assert summary[anna]["confirmed"] and summary[anna]["has_file"]
    assert world.delete(f"{base}/confirm").status_code == 200
    assert not world.get(f"/api/atemschutz/people/{anna}?year=2025").json()["medical"][0]["confirmed"]
    assert world.post(f"/api/atemschutz/people/{anna}/medical/999/confirm").status_code == 422
    assert world.delete(f"/api/atemschutz/people/{anna}/medical/999/confirm").status_code == 404


def test_lead_cannot_confirm_own_medical(world):
    with db.connection(tenancy.tenant_path("wehr-a1")) as con:
        from app import store
        leader = store.MemberDirectory(con).find_or_create("Führung", "Fritz")
    assert _set_email(world, leader, "lead@example.org").status_code == 200
    _as(world, "lead@example.org")
    medical = add_medical(world, "2025-02-01", "2026-02-01").json()["medical"][0]
    assert medical["confirmed"] is None
    assert world.post(f"/api/atemschutz/people/{leader}/medical/{medical['id']}/confirm").status_code == 422


def test_medical_entered_by_lead_counts_as_confirmed(world):
    _as(world, "lead@example.org")
    anna = world.ids["anna"]
    r = add_medical(world, "2025-02-01", "2026-02-01", f"/api/atemschutz/people/{anna}/medical")
    assert r.status_code == 200, r.text
    medical = r.json()["medical"][0]
    assert medical["confirmed"]["name"] and medical["entered_by"] and medical["has_file"]
    assert add_medical(world, "2025-02-01", "2026-02-01", f"/api/atemschutz/people/{anna}/medical", content=b"x").status_code == 422
    # PDF löschen: Datei verschwindet mit dem Nachweis
    assert world.delete(f"/api/atemschutz/people/{anna}/medical/{medical['id']}").json() == {"medical": []}
    assert _rows("wehr-a1", "SELECT COUNT(*) FROM agt_medical_file")[0][0] == 0
    assert world.delete(f"/api/atemschutz/people/{anna}/medical/{medical['id']}").status_code == 404


def test_medical_file_is_never_in_summary_pass_or_admin_views(world):
    _as(world, "anna@example.org")
    add_medical(world, "2025-02-01", "2026-02-01", content=PDF + b"UNIQUE-MARKER")
    marker = "UNIQUE-MARKER"
    for email, urls in (("anna@example.org", ["/api/atemschutz/me?year=2025", "/api/atemschutz/me/pass"]),
                        ("lead@example.org", ["/api/atemschutz/summary?year=2025", f"/api/atemschutz/people/{world.ids['anna']}",
                                              f"/api/atemschutz/people/{world.ids['anna']}/pass", "/api/atemschutz/cosign"]),
                        ("admin@example.org", ["/api/super/atemschutz"])):
        _as(world, email)
        for url in urls:
            assert marker not in world.get(url).text, url


def test_deleting_the_person_removes_the_files(world):
    _as(world, "lead@example.org")
    created = world.post("/api/admin/wehr-a1/members", json={"last_name": "Neu", "first_name": "Nora",
                                                             "email": "nora@example.org"})
    nora = next(m["id"] for m in created.json()["members"] if m["last_name"] == "Neu")
    _as(world, "nora@example.org")
    add_medical(world, "2025-02-01", "2026-02-01")
    assert _rows("wehr-a1", "SELECT COUNT(*) FROM agt_medical_file")[0][0] == 1
    _as(world, "lead@example.org")
    assert world.delete(f"/api/admin/wehr-a1/members/{nora}").status_code == 200
    assert _rows("wehr-a1", "SELECT COUNT(*) FROM agt_medical_file")[0][0] == 0


def test_transfer_leaves_pdf_and_confirmation_behind(world):
    from test_atemschutz import _second_wehr
    _second_wehr(world)
    _as(world, "anna@example.org")
    add_medical(world, "2025-02-01", "2026-02-01")
    _as(world, "lead@example.org")
    assert world.post(f"/api/admin/wehr-a1/members/{world.ids['anna']}/transfer", json={"to_slug": "wehr-a2"}).status_code == 200
    assert _rows("wehr-a1", "SELECT COUNT(*) FROM agt_medical_file")[0][0] == 0
    row = _rows("wehr-a2", "SELECT examined_on, confirmed_by, (SELECT COUNT(*) FROM agt_medical_file) FROM agt_medical")[0]
    assert tuple(row) == ("2025-02-01", None, 0)             # in der neuen Wehr muss die Wehrführung neu prüfen
