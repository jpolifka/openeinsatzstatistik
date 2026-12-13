# -*- coding: utf-8 -*-
"""Berichte aus dem Serverordner (`<Datenordner>/import`): nur Superadmin, nur Gesamtansicht einer VG."""
import os
import time

import pytest

from app import importing, pdf_report
from app.api import reports as reports_api
from conftest import grant, login, make_tenant


def _put(folder, *names):
    for name in names:
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"%PDF-1.4 x")


def test_lists_reports_sorted_with_unique_names(data_dir):
    folder = data_dir / "import"
    _put(folder, "b.pdf", "a.PDF", "x.xlsx", "unter/b.pdf", "unter/tief/c.pdf", "notiz.txt", "alles.zip", ".versteckt.pdf")
    files = importing.server_files()
    assert [shown for shown, _ in files] == ["a.PDF", "b.pdf", "x.xlsx", "b (2).pdf", "c.pdf"]
    assert all(os.path.isfile(path) and path.startswith(str(folder.resolve())) for _, path in files)


def test_missing_or_empty_folder_lists_nothing(data_dir):
    assert importing.server_files() == []
    (data_dir / "import").mkdir()
    assert importing.server_files() == []


def test_links_are_not_followed(data_dir, tmp_path_factory):
    """Ein Verweis aus dem Ordner heraus (Datei oder Ordner) liefert nichts außerhalb."""
    outside = tmp_path_factory.mktemp("outside")
    _put(outside, "fremd.pdf", "ordner/tief.pdf")
    folder = data_dir / "import"
    _put(folder, "eigen.pdf")
    os.symlink(outside / "fremd.pdf", folder / "verweis.pdf")
    os.symlink(outside / "ordner", folder / "verweisordner")
    assert [shown for shown, _ in importing.server_files()] == ["eigen.pdf"]


@pytest.fixture
def world(make_client):
    vg_a, a1 = make_tenant("wehr-a1", "vg-a")
    make_tenant("wehr-a2", "vg-a")
    grant("lead@example.org", "lead", a1)
    grant("vglead@example.org", "vg_lead", vg_a)
    return make_client(login=True)


def _as(client, email, scope):
    client.cookies.clear()
    login(client, email)
    client.cookies.set("scope", scope)
    return client


@pytest.mark.parametrize("email, scope", [("lead@example.org", "t:wehr-a1"), ("vglead@example.org", "vg:vg-a")])
def test_only_superadmin_may_read_the_server_folder(world, data_dir, email, scope):
    _put(data_dir / "import", "a.pdf")
    _as(world, email, scope)
    assert world.get("/api/reports/server").status_code == 403
    assert world.post("/api/reports/server").status_code == 403


def test_superadmin_needs_the_overview_of_a_vg(world, data_dir):
    _put(data_dir / "import", "a.pdf")
    _as(world, "admin@example.org", "t:wehr-a1")
    assert world.get("/api/reports/server").status_code == 400
    assert world.post("/api/reports/server").status_code == 400


def test_empty_folder_is_reported(world):
    _as(world, "admin@example.org", "vg:vg-a")
    assert world.get("/api/reports/server").json() == {"count": 0}
    assert world.post("/api/reports/server").status_code == 404


def test_superadmin_reads_the_folder_in_the_background(world, data_dir, monkeypatch):
    _put(data_dir / "import", "a.pdf", "b.pdf")
    seen = []
    monkeypatch.setattr(pdf_report, "extract_text", lambda path: seen.append(os.path.basename(path)) or (_ for _ in ()).throw(
        ValueError("kein Bericht")))
    budget = []
    original = reports_api.read_files
    monkeypatch.setattr(reports_api, "read_files", lambda *args, **kw: budget.append(args[4:] or kw) or original(*args, **kw))
    _as(world, "admin@example.org", "vg:vg-a")
    assert world.get("/api/reports/server").json() == {"count": 2}
    response = world.post("/api/reports/server")
    assert response.status_code == 202 and response.json()["total"] == 2
    job = response.json()["job"]
    for _ in range(100):
        status = world.get(f"/api/reports/jobs/{job}").json()
        if status["done"]:
            break
        time.sleep(0.05)
    assert status["done"] and sorted(e["file"] for e in status["errors"]) == ["a.pdf", "b.pdf"]
    assert sorted(seen) == ["a.pdf", "b.pdf"]
    assert budget == [(importing.SERVER_MAX_PARSE_SECONDS,)]       # nicht das Zeitbudget eines Uploads
    assert (data_dir / "import" / "a.pdf").exists()                # die Dateien bleiben liegen


def test_time_budget_can_be_overridden(tmp_path):
    path = tmp_path / "a.pdf"
    path.write_bytes(b"%PDF-1.4 x")
    _, errors, _ = importing.read_files([("a.pdf", str(path))], [], max_seconds=-1)
    assert "Zeitbudget" in errors[0]["message"]
