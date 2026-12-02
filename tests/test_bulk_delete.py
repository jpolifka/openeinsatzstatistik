# -*- coding: utf-8 -*-
"""Mehrere bzw. alle Einsätze auf einmal löschen (Recht incidents.bulk_delete).

Aufbau: VG A mit den Wehren A1 und A2, VG B mit der Wehr B1; je Wehr Einsätze in 2024 und 2025.
"""
import dataclasses

import pytest

from app import db, rbac, store, tenancy
from conftest import CFG, grant, login, make_tenant

USERS = {  # Adresse -> (Rolle, Bereich)
    "lead@example.org": ("lead", "A1"),
    "deputy@example.org": ("deputy_lead", "A1"),
    "editor@example.org": ("editor", "A1"),
    "vglead@example.org": ("vg_lead", "VG A"),
    "vgdeputy@example.org": ("vg_deputy", "VG A"),
    "bki@example.org": ("bki", "VG A"),
}


def _incidents(slug):
    ids = []
    with db.connection(tenancy.tenant_path(slug)) as con:
        for number, started in ((1, "2024-05-01T10:00:00"), (1, "2025-03-12T10:00:00"), (2, "2025-04-12T10:00:00")):
            ids.append(f"{slug}:" + str(store.create_incident(
                con, {"number": number, "started_at": started, "keyword": "B2", "place": "Altenau"}, source="pdf")))
    return ids


def _count(slug, year=None):
    with db.connection(tenancy.tenant_path(slug)) as con:
        return len(store.load_incidents(con, year=year))


@pytest.fixture
def world(make_client):
    vg_a, a1 = make_tenant("wehr-a1", "vg-a")
    make_tenant("wehr-a2", "vg-a")
    make_tenant("wehr-b1", "vg-b")
    ids = {slug: _incidents(slug) for slug in ("wehr-a1", "wehr-a2", "wehr-b1")}
    scopes = {"A1": a1, "VG A": vg_a}
    for email, (role, scope) in USERS.items():
        grant(email, role, scopes[scope])
    return make_client(login=True), ids


def _as(client, email, scope="t:wehr-a1"):
    client.cookies.clear()
    login(client, email)
    client.cookies.set("scope", scope)
    return client


def _items(ids):
    return {"incidents": [{"id": i, "revision": 0} for i in ids]}


@pytest.mark.parametrize("email, allowed", [
    ("lead@example.org", True), ("deputy@example.org", True), ("vglead@example.org", True),
    ("vgdeputy@example.org", True), ("admin@example.org", True),
    ("editor@example.org", False), ("bki@example.org", False),
])
def test_only_leadership_may_bulk_delete(world, email, allowed):
    client, ids = world
    _as(client, email)
    flags = {i["can_bulk_delete"] for i in client.get("/api/incidents?year=2025").json()["incidents"]}
    assert flags == {allowed}
    assert (rbac.BULK_DELETE in client.get("/api/config").json()["permissions"]) is allowed
    status = client.post("/api/incidents/delete", json=_items(ids["wehr-a1"][1:])).status_code
    assert status == (200 if allowed else 403)
    assert _count("wehr-a1") == (1 if allowed else 3)


def test_bulk_delete_checks_every_incident_first(world):
    client, ids = world
    _as(client, "lead@example.org")
    # fremde Wehr in der Auswahl → nichts gelöscht, auch nicht in der eigenen
    assert client.post("/api/incidents/delete", json=_items(ids["wehr-a1"] + ids["wehr-a2"][:1])).status_code == 403
    stale = {"incidents": [{"id": ids["wehr-a1"][0], "revision": 0}, {"id": ids["wehr-a1"][1], "revision": 7}]}
    assert client.post("/api/incidents/delete", json=stale).status_code == 409
    assert client.post("/api/incidents/delete", json=_items([ids["wehr-a1"][0], "wehr-a1:999"])).status_code == 404
    assert client.post("/api/incidents/delete", json=_items(["wehr-a1:x"])).status_code == 404
    assert client.post("/api/incidents/delete", json={"incidents": []}).status_code == 422
    assert _count("wehr-a1") == 3
    response = client.post("/api/incidents/delete", json=_items(ids["wehr-a1"][1:]))
    assert response.json() == {"deleted": 2} and _count("wehr-a1", 2025) == 0 and _count("wehr-a1", 2024) == 1


def test_bulk_delete_renumbers_by_date(world):
    client, _ = world
    _, c1 = make_tenant("wehr-c1", "vg-c", cfg=dataclasses.replace(CFG, numbering="by_date"))
    grant("lead-c@example.org", "lead", c1)
    ids = _incidents("wehr-c1")
    _as(client, "lead-c@example.org", scope="t:wehr-c1")
    assert client.post("/api/incidents/delete", json=_items(ids[1:2])).status_code == 200
    with db.connection(tenancy.tenant_path("wehr-c1")) as con:
        assert [i["number"] for i in store.load_incidents(con, year=2025)] == [1]


def test_bulk_delete_across_tenants_in_vg_overview(world):
    client, ids = world
    _as(client, "admin@example.org", scope="vg:vg-a")
    response = client.post("/api/incidents/delete", json=_items(ids["wehr-a1"][:1] + ids["wehr-a2"][:2]))
    assert response.json() == {"deleted": 3}
    assert (_count("wehr-a1"), _count("wehr-a2"), _count("wehr-b1")) == (2, 1, 3)


def test_delete_all_needs_the_name(world):
    client, _ = world
    _as(client, "lead@example.org")
    assert client.post("/api/incidents/delete-all", json={"confirm": "falsch"}).status_code == 422
    assert client.post("/api/incidents/delete-all", json={"confirm": "Wehr wehr-a1", "year": 2025}).json()["deleted"] == 2
    assert (_count("wehr-a1", 2024), _count("wehr-a1", 2025)) == (1, 0)
    assert client.post("/api/incidents/delete-all", json={"confirm": " wehr WEHR-A1 "}).json() == {
        "deleted": 1, "tenants": {"wehr-a1": 1}}
    assert (_count("wehr-a1"), _count("wehr-a2"), _count("wehr-b1")) == (0, 3, 3)


@pytest.mark.parametrize("email", ["editor@example.org", "bki@example.org"])
def test_delete_all_forbidden_without_permission(world, email):
    client, _ = world
    _as(client, email)
    assert client.post("/api/incidents/delete-all", json={"confirm": "Wehr wehr-a1"}).status_code == 403
    assert _count("wehr-a1") == 3


def test_superadmin_deletes_all_of_a_vg(world):
    client, _ = world
    _as(client, "admin@example.org", scope="vg:vg-a")
    assert client.post("/api/incidents/delete-all", json={"confirm": "Wehr wehr-a1"}).status_code == 422
    response = client.post("/api/incidents/delete-all", json={"confirm": "VG vg-a"})
    assert response.json() == {"deleted": 6, "tenants": {"wehr-a1": 3, "wehr-a2": 3}}
    assert _count("wehr-b1") == 3


def test_roles_after_migration(data_dir):
    with tenancy.central() as con:
        roles = rbac.Roles(con)
        perms = {r.key: roles.permissions(r.id) for r in roles.by_id.values() if r.vg_id is None}
    holders = {key for key, p in perms.items() if rbac.BULK_DELETE in p}
    assert holders == {"lead", "deputy_lead", "vg_lead", "vg_deputy"}
    assert rbac.BULK_DELETE in rbac.ADMIN_PERMISSIONS
