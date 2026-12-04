# -*- coding: utf-8 -*-
"""Atemschutz-Dokumentation: Endpunkte der eigenen Ansicht (`/api/atemschutz/me/…`), die Auswertung der Wehrführung und
ihr Erfassen für andere Personen (`/api/atemschutz/people/{id}/…`, `/api/atemschutz/exercise`).

Die eigenen Endpunkte nehmen keine Personen-ID entgegen: Die Person ergibt sich allein aus der angemeldeten E-Mail
(`atemschutz.member_for`) in der einen ausgewählten Wehr; Eintrags-IDs gelten nur bei dieser Person (sonst 404). Nur die
Endpunkte mit `agt.evaluate` (Wehrführung, Stellvertretung) nennen eine Person.
"""
import datetime as dt
from typing import List, Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field

from app import atemschutz, mail, tenancy
from app.api.common import access
from app.rbac import AGT_EVAL, AGT_OWN

router = APIRouter()


class _In(BaseModel):
    model_config = ConfigDict(extra="forbid")        # keine unbekannten Felder (insbesondere keine member_id)


class Source(_In):
    kind: str = Field(max_length=20)
    id: int


class EntryBase(_In):
    kind: Optional[str] = Field(default=None, max_length=20)
    started_at: Optional[str] = Field(default=None, max_length=25)
    duration_min: Optional[int] = Field(default=None, strict=True)
    place: Optional[str] = Field(default=None, max_length=atemschutz.LIMITS["place"])
    keyword: Optional[str] = Field(default=None, max_length=atemschutz.LIMITS["keyword"])
    start_bar: Optional[int] = Field(default=None, strict=True)
    end_bar: Optional[int] = Field(default=None, strict=True)
    external: bool = False
    organisation: Optional[str] = Field(default=None, max_length=atemschutz.LIMITS["organisation"])
    device: Optional[str] = Field(default=None, max_length=atemschutz.LIMITS["device"])
    reference: Optional[str] = Field(default=None, max_length=atemschutz.LIMITS["reference"])
    responsible: Optional[str] = Field(default=None, max_length=atemschutz.LIMITS["responsible"])
    revision: Optional[int] = Field(default=None, ge=0, strict=True)


class EntryIn(EntryBase):
    notes: Optional[str] = Field(default=None, max_length=atemschutz.LIMITS["notes"])
    source: Optional[Source] = None


class LeadEntryIn(EntryBase):
    """Eintrag, den eine Führungskraft für eine andere Person erfasst: ohne Notizen und ohne Quellverweis."""


class SheetIn(_In):
    """Formblatt: ein Eintrag für mehrere Personen."""
    kind: str = Field(max_length=20)
    started_at: str = Field(max_length=25)
    duration_min: int = Field(strict=True)
    place: Optional[str] = Field(default=None, max_length=atemschutz.LIMITS["place"])
    keyword: Optional[str] = Field(default=None, max_length=atemschutz.LIMITS["keyword"])
    device: Optional[str] = Field(default=None, max_length=atemschutz.LIMITS["device"])
    responsible: Optional[str] = Field(default=None, max_length=atemschutz.LIMITS["responsible"])
    member_ids: List[int] = Field(max_length=atemschutz.MAX_SHEET)
    sign: bool = False


class ReminderIn(_In):
    offsets: List[int] = Field(default_factory=list, max_length=3)


def _handle(action):
    try:
        return action()
    except atemschutz.NotFound:
        raise HTTPException(404, "Nicht gefunden.")
    except atemschutz.Stale as e:
        raise HTTPException(409, str(e))
    except ValueError as e:
        raise HTTPException(422, str(e))


def _pdf(filename, content):
    """PDF als Download (nie im Browser eingebettet), ohne Zwischenspeicher."""
    return Response(content, media_type="application/pdf", headers={
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}", "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff"})


def _upload(file):
    return file.file.read(atemschutz.MAX_FILE + 1)


def _own(a, con):
    """Die eigene Person in der ausgewählten Wehr; ohne Eintrag im Personalstamm gibt es keine Daten."""
    member_id = atemschutz.member_for(con, a.email)
    if member_id is None:
        raise HTTPException(404, "Deine E-Mail-Adresse ist im Personalstamm dieser Wehr nicht hinterlegt.")
    return atemschutz.Own(con, member_id, a.email)


@router.get("/api/atemschutz/me")
def api_me(year: Optional[int] = Query(None, ge=2000, le=2100), a: tenancy.Access = Depends(access)):
    tenant = a.current(AGT_OWN)
    with tenant.connection() as con:
        member_id = atemschutz.member_for(con, a.email)
        if member_id is None:
            return {"linked": False}
        own = atemschutz.Own(con, member_id, a.email)
        year = year or dt.date.today().year
        return {"linked": True, "year": year, "years": own.years(), "entries": own.entries(year),
                "totals": own.totals(year), "medical": own.medical(), "reminder": own.reminder(),
                "reminder_days": list(atemschutz.REMINDER_DAYS), "admin_access": own.admin_access(), "mail": mail.enabled(),
                "kinds": atemschutz.KINDS, "bar_max": atemschutz.MAX_BAR, "devices": list(atemschutz.DEVICES),
                "name": con.execute("SELECT name FROM member WHERE id = ?", (member_id,)).fetchone()["name"]}


@router.get("/api/atemschutz/me/candidates")
def api_candidates(year: Optional[int] = Query(None, ge=2000, le=2100), a: tenancy.Access = Depends(access)):
    with a.current(AGT_OWN).connection() as con:
        return {"candidates": _own(a, con).candidates(year or dt.date.today().year)}


@router.post("/api/atemschutz/me/entries")
def api_create_entry(body: EntryIn, a: tenancy.Access = Depends(access)):
    with a.current(AGT_OWN).connection() as con:
        own = _own(a, con)
        source = (body.source.kind, body.source.id) if body.source else None
        return _handle(lambda: own.create(body.model_dump(exclude={"source", "revision"}), source))


@router.put("/api/atemschutz/me/entries/{entry_id}")
def api_update_entry(entry_id: int, body: EntryIn, a: tenancy.Access = Depends(access)):
    if body.revision is None:
        raise HTTPException(428, "Zum Ändern ist die aktuelle Revision des Eintrags erforderlich.")
    with a.current(AGT_OWN).connection() as con:
        own = _own(a, con)
        return _handle(lambda: own.update(entry_id, body.revision, body.model_dump(exclude={"source", "revision"})))


@router.delete("/api/atemschutz/me/entries/{entry_id}")
def api_delete_entry(entry_id: int, revision: Optional[int] = None, a: tenancy.Access = Depends(access)):
    if revision is None:
        raise HTTPException(428, "Zum Löschen ist die aktuelle Revision des Eintrags erforderlich.")
    with a.current(AGT_OWN).connection() as con:
        own = _own(a, con)
        _handle(lambda: own.delete(entry_id, revision))
    return {"ok": True}


@router.post("/api/atemschutz/me/medical")
def api_add_medical(examined_on: str = Form(max_length=10), valid_until: str = Form(max_length=10),
                    file: UploadFile = File(...), a: tenancy.Access = Depends(access)):
    """G26.3-Nachweis: Daten und PDF der Bescheinigung; er gilt, sobald die Wehrführung ihn bestätigt hat."""
    content = _upload(file)
    with a.current(AGT_OWN).connection() as con:
        own = _own(a, con)
        return {"medical": _handle(lambda: own.add_medical(examined_on, valid_until, file.filename, content))}


@router.get("/api/atemschutz/me/medical/{medical_id}/file")
def api_medical_file(medical_id: int, a: tenancy.Access = Depends(access)):
    with a.current(AGT_OWN).connection() as con:
        return _pdf(*_handle(lambda: _own(a, con).medical_file(medical_id)))


@router.get("/api/atemschutz/me/pass")
def api_pass(a: tenancy.Access = Depends(access)):
    """Atemschutzpass: alle Einträge (ohne Notizen und Drücke) und G26.3-Nachweise der eigenen Person."""
    with a.current(AGT_OWN).connection() as con:
        return _own(a, con).pass_data()


@router.delete("/api/atemschutz/me/medical/{medical_id}")
def api_delete_medical(medical_id: int, a: tenancy.Access = Depends(access)):
    with a.current(AGT_OWN).connection() as con:
        own = _own(a, con)
        return {"medical": _handle(lambda: own.delete_medical(medical_id))}


@router.put("/api/atemschutz/me/reminder")
def api_set_reminder(body: ReminderIn, a: tenancy.Access = Depends(access)):
    if body.offsets and not mail.enabled():
        raise HTTPException(422, "Auf diesem Server ist kein Mailversand eingerichtet.")
    with a.current(AGT_OWN).connection() as con:
        own = _own(a, con)
        return {"reminder": _handle(lambda: own.set_reminder(body.offsets))}


@router.get("/api/atemschutz/summary")
def api_summary(year: Optional[int] = Query(None, ge=2000, le=2100), a: tenancy.Access = Depends(access)):
    """Auswertung der Wehrführung: je Person Summen; die Einträge selbst liefert `/people/{id}`."""
    tenant = a.current(AGT_EVAL)
    year = year or dt.date.today().year
    with tenant.connection() as con:
        atemschutz.audit(con, a.email, "agt.summary.view")
        people = atemschutz.summary(con, year)
        return {"year": year, "years": atemschutz.summary_years(con), "people": people,
                "requirements": atemschutz.requirements(people), "yearly": list(atemschutz.YEARLY),
                "kinds": atemschutz.KINDS, "devices": list(atemschutz.DEVICES)}


@router.get("/api/atemschutz/people/{member_id}")
def api_person(member_id: int, year: Optional[int] = Query(None, ge=2000, le=2100), a: tenancy.Access = Depends(access)):
    """Wehrführung und Stellvertretung halten die Atemschutz-Einsätze nach: alle Einträge einer Person und ihre G26.3
    (ohne Notizen); jeder Abruf wird mit Person protokolliert."""
    tenant = a.current(AGT_EVAL)
    with tenant.connection() as con:
        return _handle(lambda: atemschutz.person_detail(con, member_id, year or dt.date.today().year, a.email))


class CosignIn(_In):
    revision: int = Field(ge=0, strict=True)


@router.get("/api/atemschutz/cosign")
def api_cosign_list(year: Optional[int] = Query(None, ge=2000, le=2100), a: tenancy.Access = Depends(access)):
    """Einträge zum Abzeichnen (Wehrführung und Stellvertretung): Einzeleinträge ohne Notizen; jeder Abruf wird protokolliert."""
    tenant = a.current(AGT_EVAL)
    year = year or dt.date.today().year
    with tenant.connection() as con:
        atemschutz.audit(con, a.email, "agt.cosign.view")
        return {"year": year, "years": atemschutz.summary_years(con), "entries": atemschutz.cosign_list(con, year),
                "kinds": atemschutz.KINDS}


@router.post("/api/atemschutz/cosign/{entry_id}")
def api_cosign(entry_id: int, body: CosignIn, a: tenancy.Access = Depends(access)):
    with a.current(AGT_EVAL).connection() as con:
        _handle(lambda: atemschutz.cosign(con, entry_id, body.revision, a.email))
        return {"ok": True}


@router.delete("/api/atemschutz/cosign/{entry_id}")
def api_uncosign(entry_id: int, a: tenancy.Access = Depends(access)):
    with a.current(AGT_EVAL).connection() as con:
        _handle(lambda: atemschutz.uncosign(con, entry_id, a.email))
        return {"ok": True}


# ---------------------------------------------------------------- Erfassen für andere Personen (Wehrführung)
def _lead(a, con, member_id):
    return atemschutz.lead_own(con, member_id, a.email)


@router.get("/api/atemschutz/people/{member_id}/pass")
def api_person_pass(member_id: int, a: tenancy.Access = Depends(access)):
    with a.current(AGT_EVAL).connection() as con:
        own = _handle(lambda: _lead(a, con, member_id))
        atemschutz.audit(con, a.email, "agt.person.view", member_id)
        return own.pass_data()


@router.post("/api/atemschutz/people/{member_id}/entries")
def api_lead_create_entry(member_id: int, body: LeadEntryIn, a: tenancy.Access = Depends(access)):
    with a.current(AGT_EVAL).connection() as con:
        own = _handle(lambda: _lead(a, con, member_id))
        return _handle(lambda: own.create(body.model_dump(exclude={"revision"})))


@router.put("/api/atemschutz/people/{member_id}/entries/{entry_id}")
def api_lead_update_entry(member_id: int, entry_id: int, body: LeadEntryIn, a: tenancy.Access = Depends(access)):
    if body.revision is None:
        raise HTTPException(428, "Zum Ändern ist die aktuelle Revision des Eintrags erforderlich.")
    with a.current(AGT_EVAL).connection() as con:
        own = _handle(lambda: _lead(a, con, member_id))
        entry = _handle(lambda: own.update(entry_id, body.revision, body.model_dump(exclude={"revision"})))
        entry.pop("notes", None)
        return entry


@router.delete("/api/atemschutz/people/{member_id}/entries/{entry_id}")
def api_lead_delete_entry(member_id: int, entry_id: int, revision: Optional[int] = None,
                          a: tenancy.Access = Depends(access)):
    if revision is None:
        raise HTTPException(428, "Zum Löschen ist die aktuelle Revision des Eintrags erforderlich.")
    with a.current(AGT_EVAL).connection() as con:
        own = _handle(lambda: _lead(a, con, member_id))
        _handle(lambda: own.delete(entry_id, revision))
    return {"ok": True}


@router.post("/api/atemschutz/people/{member_id}/medical")
def api_lead_add_medical(member_id: int, examined_on: str = Form(max_length=10), valid_until: str = Form(max_length=10),
                         file: UploadFile = File(...), a: tenancy.Access = Depends(access)):
    """Nachweis für eine andere Person eintragen; er gilt als von der erfassenden Führungskraft bestätigt."""
    content = _upload(file)
    with a.current(AGT_EVAL).connection() as con:
        own = _handle(lambda: _lead(a, con, member_id))
        return {"medical": _handle(lambda: own.add_medical(examined_on, valid_until, file.filename, content))}


@router.delete("/api/atemschutz/people/{member_id}/medical/{medical_id}")
def api_lead_delete_medical(member_id: int, medical_id: int, a: tenancy.Access = Depends(access)):
    with a.current(AGT_EVAL).connection() as con:
        own = _handle(lambda: _lead(a, con, member_id))
        return {"medical": _handle(lambda: own.delete_medical(medical_id))}


@router.get("/api/atemschutz/people/{member_id}/medical/{medical_id}/file")
def api_lead_medical_file(member_id: int, medical_id: int, a: tenancy.Access = Depends(access)):
    with a.current(AGT_EVAL).connection() as con:
        own = _handle(lambda: _lead(a, con, member_id))
        return _pdf(*_handle(lambda: own.medical_file(medical_id)))


@router.post("/api/atemschutz/people/{member_id}/medical/{medical_id}/confirm")
def api_confirm_medical(member_id: int, medical_id: int, a: tenancy.Access = Depends(access)):
    with a.current(AGT_EVAL).connection() as con:
        _handle(lambda: atemschutz.confirm_medical(con, member_id, medical_id, a.email))
        return {"ok": True}


@router.delete("/api/atemschutz/people/{member_id}/medical/{medical_id}/confirm")
def api_unconfirm_medical(member_id: int, medical_id: int, a: tenancy.Access = Depends(access)):
    with a.current(AGT_EVAL).connection() as con:
        _handle(lambda: atemschutz.unconfirm_medical(con, member_id, medical_id, a.email))
        return {"ok": True}


@router.post("/api/atemschutz/exercise")
def api_exercise_sheet(body: SheetIn, a: tenancy.Access = Depends(access)):
    """Formblatt einer Atemschutzübung: ein Eintrag je gewählter Person (Wehrführung, Stellvertretung)."""
    with a.current(AGT_EVAL).connection() as con:
        fields = body.model_dump(exclude={"member_ids", "sign"})
        return _handle(lambda: atemschutz.exercise_sheet(con, fields, body.member_ids, a.email, body.sign))
