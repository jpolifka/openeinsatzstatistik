# -*- coding: utf-8 -*-
"""Persönliche Atemschutz-Dokumentation: Einsatz, Übung, Streckendurchgang und G26.3 – je Person, nur für sie selbst.

Harte Leitplanken (siehe Tests in tests/test_atemschutz.py):
- Alles, was eine Person sieht oder ändert, läuft über `Own(con, member_id)`; jede SQL-Anweisung dort enthält
  `member_id = ?` – auch bei Änderung und Löschen (eine Eintrags-ID allein reicht nie).
- Die Person wird nie vom Aufrufer genannt, sondern aus der angemeldeten E-Mail bestimmt (`member_for`).
- Personenübergreifend lesen nur die Funktionen der Wehrführung: `summary` (nur Summen), das Nachhalten je Person
  (`person_detail`: alle Einträge ohne Notizen und G26.3, protokolliert) und die Abzeichnung einzelner
  Einträge (`cosign_list`, `cosign`, `uncosign`); sie stehen in SUMMARY_FUNCTIONS, und der Test über den Quelltext lässt
  nur dort SQL ohne `member_id` zu. Abgezeichnet wird mit dem Namen der abzeichnenden Person; die Abzeichnung gilt nur für
  die abgezeichnete Revision des Eintrags.
- Führungskräfte (`agt.evaluate`) erfassen Einträge und G26.3-Nachweise auch für andere Personen (z. B. ohne Handy): über
  `lead_own` entsteht wieder ein `Own` genau dieser Person (alle SQL bleibt an `member_id` gebunden), jede Handlung
  steht als `agt.lead.…` im Protokoll und der Eintrag trägt den Namen der erfassenden Person (`entered_by`). Notizen
  sehen und ändern sie nie.
- G26.3-Nachweise gibt es nur mit PDF der Bescheinigung (`agt_medical_file`); die Wehrführung bestätigt sie. Das PDF
  sieht nur die Person selbst und die Wehrführung (jeder Abruf wird protokolliert).
- Die Tabellen agt_* fließen nie in `metrics`, Einsatzauswertungen, Export oder VG-Gesamtansicht ein.
"""
import datetime as dt
import hashlib
import json
import os
import re

from app.timeutil import normalize_iso, parse_iso

KINDS = {"einsatz": "Einsatz", "uebung_einsatz": "Übung unter Einsatzbedingungen", "uebung": "Übung",
         "strecke": "Streckendurchgang"}
# Pflicht je Kalenderjahr (FwDV 7): Belastungsübung in der Übungsstrecke und Übung unter Einsatzbedingungen
YEARLY = ("strecke", "uebung_einsatz")
DEVICES = ("Behältergerät", "Langzeitgerät", "Filtergerät")      # Vorschläge für die Geräteart (Freitext)
MAX_FILE = 5 * 1024 * 1024                                       # PDF der G26.3-Bescheinigung
MEDICAL_FIELDS = ("id", "examined_on", "valid_until", "revision", "entered_by", "confirmed_by", "confirmed_at")
SOURCE_KINDS = {"incident": "einsatz", "training": "uebung"}
REMINDER_DAYS = (60, 30, 14)         # zwei Monate, ein Monat, zwei Wochen vor Ablauf der G26.3
MAX_BAR = 400
MAX_ENTRIES = 5000                   # je Person (Schutz vor Fluten)
MAX_MEDICAL = 100
MAX_SHEET = 200                      # Personen je Formblatt
LIMITS = {"place": 120, "keyword": 120, "organisation": 120, "notes": 1000, "device": 60, "reference": 40,
          "responsible": 80}
# Funktionen, die über mehrere Personen lesen dürfen (Allowlist für den Quelltexttest)
SUMMARY_FUNCTIONS = ("summary", "summary_years", "reminder_candidates", "integrity", "recent_audit", "people_list",
                     "signer_name", "cosign_list", "cosign", "uncosign", "person_detail", "lead_own", "exercise_sheet",
                     "confirm_medical", "unconfirm_medical")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class Stale(ValueError):
    """Der Eintrag wurde seit dem Öffnen geändert."""


class NotFound(LookupError):
    """Kein solcher Eintrag bei dieser Person (auch für Einträge anderer Personen – kein Existenz-Orakel)."""


def member_for(con, email):
    """ID der Person, deren E-Mail im Personenstamm die angemeldete ist (aktiv); sonst None. Die einzige Stelle, an der
    aus einer Anmeldung eine Person wird."""
    email = (email or "").strip().lower()
    if not email:
        return None
    row = con.execute("SELECT id FROM member WHERE lower(email) = ? AND active = 1", (email,)).fetchone()
    return row["id"] if row else None


def audit(con, email, action, member_id=None):
    """Zugriffsprotokoll (nur anhängbar, ohne Werte)."""
    con.execute("INSERT INTO agt_audit (email, action, member_id) VALUES (?, ?, ?)", (email or "lokal", action, member_id))


def _text(fields, name):
    value = (fields.get(name) or "").strip() or None
    if value and len(value) > LIMITS[name]:
        raise ValueError(f"Zu lang: {name} (höchstens {LIMITS[name]} Zeichen).")
    return value


def _bar(value, label):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= MAX_BAR:
        raise ValueError(f"{label}: ganze Zahl von 0 bis {MAX_BAR} bar.")
    return value


def clean_entry(fields):
    """Geprüfte Felder eines Eintrags; Ende = Beginn + Dauer."""
    kind = fields.get("kind")
    if kind not in KINDS:
        raise ValueError("Art: Einsatz, Übung (auch unter Einsatzbedingungen) oder Streckendurchgang.")
    try:
        started = parse_iso(fields.get("started_at"))
    except ValueError:
        started = None
    if not started:
        raise ValueError("Bitte den Beginn mit Datum und Uhrzeit angeben.")
    minutes = fields.get("duration_min")
    if isinstance(minutes, bool) or not isinstance(minutes, int) or not 1 <= minutes <= 1440:
        raise ValueError("Dauer: 1 bis 1440 Minuten.")
    start_bar, end_bar = _bar(fields.get("start_bar"), "Startdruck"), _bar(fields.get("end_bar"), "Enddruck")
    if (start_bar is None) != (end_bar is None):
        raise ValueError("Start- und Enddruck bitte beide angeben oder beide leer lassen.")
    if end_bar is not None and end_bar > start_bar:
        raise ValueError("Der Enddruck kann nicht höher sein als der Startdruck.")
    external = bool(fields.get("external"))
    organisation = _text(fields, "organisation")
    if external and not organisation:
        raise ValueError("Bei einem Fremdeintrag bitte die Organisation angeben (z. B. Werkfeuerwehr).")
    return {"kind": kind, "started_at": normalize_iso(fields["started_at"]),
            "ended_at": (started + dt.timedelta(minutes=minutes)).isoformat(timespec="seconds"),
            "duration_min": minutes, "place": _text(fields, "place"), "keyword": _text(fields, "keyword"),
            "start_bar": start_bar, "end_bar": end_bar, "external": int(external),
            "organisation": organisation if external else None, "notes": _text(fields, "notes"),
            "device": _text(fields, "device"), "reference": _text(fields, "reference"),
            "responsible": _text(fields, "responsible")}


def _day(value, label):
    if not isinstance(value, str) or not DATE.match(value):
        raise ValueError(f"{label}: Datum im Format JJJJ-MM-TT.")
    try:
        return dt.date.fromisoformat(value)
    except ValueError:
        raise ValueError(f"{label}: kein gültiges Datum.")


def clean_pdf(filename, content):
    """Prüft das PDF der G26.3-Bescheinigung (Größe, Dateikopf) und liefert einen unbedenklichen Dateinamen."""
    if not content:
        raise ValueError("Bitte die Bescheinigung der Untersuchung als PDF anhängen.")
    if len(content) > MAX_FILE:
        raise ValueError("Die PDF-Datei ist größer als 5 MB.")
    if not content.startswith(b"%PDF-"):
        raise ValueError("Bitte eine PDF-Datei anhängen.")
    name = os.path.basename((filename or "").replace("\\", "/")).strip() or "G26-3.pdf"
    name = re.sub(r"[^\w .()\-]", "_", name)[:100]
    return name if name.lower().endswith(".pdf") else name + ".pdf"


def requirements(people):
    """Wer hat die jährlichen Übungen (Strecke, Übung unter Einsatzbedingungen) im Jahr schon gemacht? Gezählt werden die
    Geräteträger (`carrier`) aus `summary`."""
    carriers = [p for p in people if p["carrier"]]
    return {k: {"done": sum(1 for p in carriers if p["kinds"][k]["count"]), "of": len(carriers)} for k in YEARLY}


def entry_json(row):
    r = dict(row)
    r.pop("member_id", None)
    r["used_bar"] = r["start_bar"] - r["end_bar"] if r["start_bar"] is not None and r["end_bar"] is not None else None
    r["external"] = bool(r["external"])
    return r


class Own:
    """Zugriff auf die Atemschutz-Daten genau einer Person. Alle Methoden binden `member_id` in jede Abfrage."""

    def __init__(self, con, member_id, email=None, lead=False):
        if not isinstance(member_id, int) or isinstance(member_id, bool):
            raise TypeError("member_id fehlt")
        self.con, self.member_id, self.email, self.lead = con, member_id, email, lead

    def _log(self, action):
        # Handelt die Führungskraft für die Person, steht das im Protokoll (agt.lead.…)
        audit(self.con, self.email, "agt.lead." + action[4:] if self.lead else action, self.member_id)

    # ------------------------------------------------------------ Einträge
    def years(self):
        rows = self.con.execute("SELECT DISTINCT substr(started_at, 1, 4) AS y FROM agt_entry WHERE member_id = ? "
                                "ORDER BY y DESC", (self.member_id,))
        years = [int(r["y"]) for r in rows]
        today = dt.date.today().year
        return years if today in years else [today] + years

    def entries(self, year):
        rows = self.con.execute("SELECT * FROM agt_entry WHERE member_id = ? AND substr(started_at, 1, 4) = ? "
                                "ORDER BY started_at DESC, id DESC", (self.member_id, f"{year:04d}"))
        return self._with_cosign([entry_json(r) for r in rows])

    def _with_cosign(self, entries):
        """Hängt jedem Eintrag `cosign` an: None (nicht abgezeichnet) oder {name, at, valid}."""
        given = {r["entry_id"]: r for r in self.con.execute(
            "SELECT entry_id, revision, name, at FROM agt_cosign WHERE member_id = ?", (self.member_id,))}
        for e in entries:
            row = given.get(e["id"])
            e["cosign"] = {"name": row["name"], "at": row["at"], "valid": row["revision"] == e["revision"]} if row else None
        return entries

    def totals(self, year):
        """Minuten und Anzahl je Art im Jahr (nur diese Person)."""
        result = {k: {"count": 0, "minutes": 0} for k in KINDS}
        for r in self.con.execute("SELECT kind, COUNT(*) AS n, SUM(duration_min) AS m FROM agt_entry "
                                  "WHERE member_id = ? AND substr(started_at, 1, 4) = ? GROUP BY kind",
                                  (self.member_id, f"{year:04d}")):
            result[r["kind"]] = {"count": r["n"], "minutes": r["m"] or 0}
        return result

    def entry(self, entry_id):
        row = self.con.execute("SELECT * FROM agt_entry WHERE id = ? AND member_id = ?",
                               (entry_id, self.member_id)).fetchone()
        if not row:
            raise NotFound
        return self._with_cosign([entry_json(row)])[0]

    def _guard_count(self, table, limit):
        # table kommt nur aus dem Code (zwei feste Namen)
        if self.con.execute(f"SELECT COUNT(*) FROM {table} WHERE member_id = ?", (self.member_id,)).fetchone()[0] >= limit:
            raise ValueError("Es sind zu viele Einträge vorhanden.")

    def create(self, fields, source=None):
        """Neuer Eintrag. source = (Art, ID) übernimmt Stichwort/Beginn/Ort aus einem Einsatz bzw. einer Übung, an dem die
        Person laut Anwesenheit teilgenommen hat; Dauer und Druck kommen vom Benutzer (sonst Dauer der Quelle)."""
        self._guard_count("agt_entry", MAX_ENTRIES)
        source_kind = source_id = None
        if source:
            source_kind, source_id = source
            origin = self.source_fields(source_kind, source_id)
            fields = {**origin, **{k: v for k, v in fields.items() if k in ("duration_min", "start_bar", "end_bar", "notes",
                                                                           "device", "responsible") and v is not None},
                      "kind": SOURCE_KINDS[source_kind], "external": False,
                      "duration_min": fields.get("duration_min") or origin.get("duration_min")}
        clean = clean_entry(fields)
        entered_by = signer_name(self.con, self.email) if self.lead else None
        try:
            entry_id = self.con.execute(
                "INSERT INTO agt_entry (member_id, kind, started_at, ended_at, duration_min, place, keyword, start_bar, "
                "end_bar, external, organisation, notes, device, reference, responsible, entered_by, source_kind, source_id) "
                "VALUES (:member_id, :kind, :started_at, :ended_at, :duration_min, :place, :keyword, :start_bar, :end_bar, "
                ":external, :organisation, :notes, :device, :reference, :responsible, :entered_by, :source_kind, :source_id)",
                {**clean, "member_id": self.member_id, "source_kind": source_kind, "source_id": source_id,
                 "entered_by": entered_by}).lastrowid
        except Exception as e:
            if "UNIQUE" in str(e):
                raise ValueError("Diese Teilnahme ist schon übernommen.")
            raise
        self._log("agt.entry.create")
        return self.entry(entry_id)

    def update(self, entry_id, revision, fields):
        current = self.entry(entry_id)
        if current["revision"] != revision:
            raise Stale("Der Eintrag wurde zwischenzeitlich geändert. Bitte neu laden.")
        if current["source_kind"]:
            # Herkunft bleibt: Art und Beginn stammen aus der Statistik, angepasst werden Dauer, Druck und Notizen
            fields = {**current, **{k: v for k, v in fields.items() if k in ("duration_min", "start_bar", "end_bar", "notes",
                                                                           "place", "device", "responsible")}}
        if self.lead:
            fields = {**fields, "notes": current["notes"]}          # Notizen bleiben bei der Person, wie sie sind
        clean = clean_entry(fields)
        cursor = self.con.execute(
            "UPDATE agt_entry SET kind = :kind, started_at = :started_at, ended_at = :ended_at, duration_min = :duration_min, "
            "place = :place, keyword = :keyword, start_bar = :start_bar, end_bar = :end_bar, external = :external, "
            "organisation = :organisation, notes = :notes, device = :device, reference = :reference, "
            "responsible = :responsible, revision = revision + 1, modified = datetime('now', 'localtime') "
            "WHERE id = :id AND member_id = :member_id AND revision = :revision",
            {**clean, "id": entry_id, "member_id": self.member_id, "revision": revision})
        if cursor.rowcount != 1:
            raise Stale("Der Eintrag wurde zwischenzeitlich geändert. Bitte neu laden.")
        self._log("agt.entry.update")
        return self.entry(entry_id)

    def delete(self, entry_id, revision):
        cursor = self.con.execute("DELETE FROM agt_entry WHERE id = ? AND member_id = ? AND revision = ?",
                                  (entry_id, self.member_id, revision))
        if cursor.rowcount != 1:
            self.entry(entry_id)                  # fremd oder unbekannt → NotFound
            raise Stale("Der Eintrag wurde zwischenzeitlich geändert. Bitte neu laden.")
        self._log("agt.entry.delete")

    # ------------------------------------------------------------ Übernahme aus der Statistik
    def source_fields(self, kind, source_id):
        """Felder aus einem Einsatz bzw. einer Übung – nur wenn diese Person dort teilgenommen hat, sonst NotFound."""
        if kind == "incident":
            row = self.con.execute(
                "SELECT i.started_at, i.ended_at, i.keyword, i.place, i.number, i.year FROM incident i "
                "JOIN attendance a ON a.incident_id = i.id "
                "WHERE i.id = ? AND a.member_id = ?", (source_id, self.member_id)).fetchone()
        elif kind == "training":
            row = self.con.execute(
                "SELECT t.started_at, t.ended_at, t.topic AS keyword, t.place FROM training t "
                "JOIN training_attendance a ON a.training_id = t.id WHERE t.id = ? AND a.member_id = ?",
                (source_id, self.member_id)).fetchone()
        else:
            raise NotFound
        if not row:
            raise NotFound
        origin = dict(row)
        number, year = origin.pop("number", None), origin.pop("year", None)
        if number is not None:
            origin["reference"] = f"{number}/{year}"
        if origin["started_at"] and origin["ended_at"]:
            try:
                minutes = round((parse_iso(origin["ended_at"]) - parse_iso(origin["started_at"])).total_seconds() / 60)
                origin["duration_min"] = minutes if 1 <= minutes <= 1440 else None
            except (ValueError, TypeError):
                origin["duration_min"] = None
        else:
            origin["duration_min"] = None
        return origin

    def candidates(self, year):
        """Einsätze und Übungen des Jahres, an denen die Person teilgenommen hat (nur öffentliche Felder, keine Namen
        anderer), mit Kennzeichen, ob schon übernommen."""
        taken = {(r["source_kind"], r["source_id"]) for r in self.con.execute(
            "SELECT source_kind, source_id FROM agt_entry WHERE member_id = ? AND source_kind IS NOT NULL",
            (self.member_id,))}
        result = []
        for r in self.con.execute(
                "SELECT i.id, i.number, i.started_at, i.ended_at, i.keyword, i.place FROM incident i "
                "JOIN attendance a ON a.incident_id = i.id WHERE a.member_id = ? AND i.year = ? "
                "ORDER BY i.started_at DESC", (self.member_id, year)):
            result.append({**dict(r), "source": "incident", "taken": ("incident", r["id"]) in taken})
        for r in self.con.execute(
                "SELECT t.id, t.started_at, t.ended_at, t.topic AS keyword, t.place FROM training t "
                "JOIN training_attendance a ON a.training_id = t.id WHERE a.member_id = ? AND t.year = ? "
                "ORDER BY t.started_at DESC", (self.member_id, year)):
            result.append({**dict(r), "number": None, "source": "training", "taken": ("training", r["id"]) in taken})
        return sorted(result, key=lambda c: c["started_at"] or "", reverse=True)

    # ------------------------------------------------------------ G26.3
    def medical(self):
        rows = self.con.execute(
            "SELECT m.id, m.examined_on, m.valid_until, m.revision, m.entered_by, m.confirmed_by, m.confirmed_at, "
            "(SELECT f.size FROM agt_medical_file f WHERE f.medical_id = m.id AND f.member_id = ?) AS file_size "
            "FROM agt_medical m WHERE m.member_id = ? ORDER BY m.valid_until DESC, m.id DESC",
            (self.member_id, self.member_id))
        return [{**{k: r[k] for k in ("id", "examined_on", "valid_until", "revision", "entered_by")},
                 "has_file": r["file_size"] is not None,
                 "confirmed": {"name": r["confirmed_by"], "at": r["confirmed_at"]} if r["confirmed_by"] else None}
                for r in rows]

    def add_medical(self, examined_on, valid_until, filename=None, content=None):
        """Nachweis der Untersuchung – nur mit dem PDF der Bescheinigung. Von der Wehrführung erfasste Nachweise gelten als
        von ihr bestätigt; die der Person selbst wartet auf die Bestätigung."""
        self._guard_count("agt_medical", MAX_MEDICAL)
        examined, valid = _day(examined_on, "Untersuchung"), _day(valid_until, "Nächste Prüfung")
        if valid < examined:
            raise ValueError("Die nächste Prüfung liegt vor der Untersuchung.")
        if valid > examined + dt.timedelta(days=366 * 5):
            raise ValueError("Die nächste Prüfung liegt mehr als fünf Jahre nach der Untersuchung.")
        name = clean_pdf(filename, content)
        by = signer_name(self.con, self.email) if self.lead else None
        medical_id = self.con.execute(
            "INSERT INTO agt_medical (member_id, examined_on, valid_until, entered_by, confirmed_by, confirmed_at) "
            "VALUES (?, ?, ?, ?, ?, CASE WHEN ? IS NULL THEN NULL ELSE datetime('now', 'localtime') END)",
            (self.member_id, examined.isoformat(), valid.isoformat(), by, by, by)).lastrowid
        self.con.execute("INSERT INTO agt_medical_file (medical_id, member_id, filename, size, sha256, content) "
                         "VALUES (?, ?, ?, ?, ?, ?)",
                         (medical_id, self.member_id, name, len(content), hashlib.sha256(content).hexdigest(), content))
        self._log("agt.medical.create")
        return self.medical()

    def medical_file(self, medical_id):
        """(Dateiname, PDF) des Nachweises; die Einsicht der Wehrführung wird protokolliert."""
        row = self.con.execute("SELECT filename, content FROM agt_medical_file WHERE medical_id = ? AND member_id = ?",
                               (medical_id, self.member_id)).fetchone()
        if not row:
            raise NotFound
        if self.lead:
            self._log("agt.medical.file.view")
        return row["filename"], bytes(row["content"])

    def delete_medical(self, medical_id):
        self.con.execute("DELETE FROM agt_medical_file WHERE medical_id = ? AND member_id = ?", (medical_id, self.member_id))
        if self.con.execute("DELETE FROM agt_medical WHERE id = ? AND member_id = ?",
                            (medical_id, self.member_id)).rowcount != 1:
            raise NotFound
        self._log("agt.medical.delete")
        return self.medical()

    # ------------------------------------------------------------ Atemschutzpass
    def pass_data(self):
        """Alles für den Atemschutzpass (alle Jahre, ohne Notizen und Drücke)."""
        entries = self._with_cosign([entry_json(r) for r in self.con.execute(
            "SELECT * FROM agt_entry WHERE member_id = ? ORDER BY started_at, id", (self.member_id,))])
        for e in entries:
            for key in ("notes", "start_bar", "end_bar", "used_bar"):
                e.pop(key, None)
        name = self.con.execute("SELECT name FROM member WHERE id = ?", (self.member_id,)).fetchone()["name"]
        return {"name": name, "entries": entries, "medical": self.medical(), "kinds": KINDS}

    def has_entry(self, kind, started_at, duration_min):
        return bool(self.con.execute(
            "SELECT 1 FROM agt_entry WHERE member_id = ? AND kind = ? AND started_at = ? AND duration_min = ?",
            (self.member_id, kind, started_at, duration_min)).fetchone())

    # ------------------------------------------------------------ Einsicht durch Superadmins
    def admin_view(self):
        """Lesende Einsicht eines Superadmins (Support/Prüfung): alle Einträge der Person. Die Einsicht wird mit Person und
        Zeitpunkt protokolliert und ist für die Person selbst sichtbar (admin_access)."""
        self._log("agt.admin.view")
        row = self.con.execute("SELECT name, email FROM member WHERE id = ?", (self.member_id,)).fetchone()
        entries = [entry_json(r) for r in self.con.execute(
            "SELECT * FROM agt_entry WHERE member_id = ? ORDER BY started_at DESC, id DESC", (self.member_id,))]
        return {"id": self.member_id, "name": row["name"], "email": row["email"], "entries": entries,
                "medical": self.medical(), "reminder": self.reminder()}

    def admin_access(self, limit=20):
        """Wer hat die Daten dieser Person als Superadmin eingesehen (zuletzt)."""
        return [{"email": r["email"], "at": r["at"]} for r in self.con.execute(
            "SELECT email, at FROM agt_audit WHERE member_id = ? AND action = 'agt.admin.view' ORDER BY id DESC LIMIT ?",
            (self.member_id, limit))]

    # ------------------------------------------------------------ Wehrwechsel
    def export_anonymous(self):
        """Alles dieser Person für den Wechsel in eine andere Wehr – anonymisiert: ohne Verweise auf Einsätze und Übungen der
        bisherigen Wehr (Quelle), ohne Stichwort bzw. Thema, ohne Einsatznummer und Notizen (Freitext kann Dritte nennen).
        Die PDF-Nachweise der G26.3 und ihre Bestätigung bleiben in der bisherigen Wehr: die neue Wehrführung prüft neu."""
        entries = [dict(r) for r in self.con.execute(
            "SELECT kind, started_at, ended_at, duration_min, place, start_bar, end_bar, external, organisation, device, "
            "responsible FROM agt_entry WHERE member_id = ? ORDER BY started_at", (self.member_id,))]
        medical = [dict(r) for r in self.con.execute(
            "SELECT examined_on, valid_until FROM agt_medical WHERE member_id = ? ORDER BY valid_until",
            (self.member_id,))]
        return {"entries": entries, "medical": medical, "reminder": self.reminder()}

    def absorb(self, data):
        """Daten aus export_anonymous übernehmen (schon vorhandene identische Zeilen werden nicht doppelt angelegt)."""
        for e in data["entries"]:
            if not self.con.execute(
                    "SELECT 1 FROM agt_entry WHERE member_id = ? AND kind = ? AND started_at = ? AND duration_min = ?",
                    (self.member_id, e["kind"], e["started_at"], e["duration_min"])).fetchone():
                self._guard_count("agt_entry", MAX_ENTRIES)
                self.con.execute(
                    "INSERT INTO agt_entry (member_id, kind, started_at, ended_at, duration_min, place, keyword, start_bar, "
                    "end_bar, external, organisation, device, responsible) VALUES (:member_id, :kind, :started_at, :ended_at, "
                    ":duration_min, :place, NULL, :start_bar, :end_bar, :external, :organisation, :device, :responsible)", {**e, "member_id": self.member_id})
        for m in data["medical"]:
            if not self.con.execute("SELECT 1 FROM agt_medical WHERE member_id = ? AND examined_on = ? AND valid_until = ?",
                                    (self.member_id, m["examined_on"], m["valid_until"])).fetchone():
                self._guard_count("agt_medical", MAX_MEDICAL)
                self.con.execute("INSERT INTO agt_medical (member_id, examined_on, valid_until) VALUES (?, ?, ?)",
                                 (self.member_id, m["examined_on"], m["valid_until"]))
        if data["reminder"] and not self.reminder():
            self.set_reminder(data["reminder"])
        self._log("agt.transfer.in")

    def erase(self):
        """Alle Atemschutz-Daten dieser Person löschen (nach dem Wechsel in eine andere Wehr)."""
        self._log("agt.transfer.out")
        for table in ("agt_cosign", "agt_entry", "agt_medical_file", "agt_medical", "agt_reminder_sent", "agt_reminder"):
            self.con.execute(f"DELETE FROM {table} WHERE member_id = ?", (self.member_id,))

    # ------------------------------------------------------------ Erinnerung
    def reminder(self):
        row = self.con.execute("SELECT offsets FROM agt_reminder WHERE member_id = ?", (self.member_id,)).fetchone()
        return sorted(json.loads(row["offsets"]), reverse=True) if row else []

    def set_reminder(self, offsets):
        offsets = sorted({int(o) for o in offsets})
        if set(offsets) - set(REMINDER_DAYS):
            raise ValueError("Erinnerung: 2 Monate, 1 Monat oder 2 Wochen vor Ablauf.")
        if offsets:
            self.con.execute("INSERT INTO agt_reminder (member_id, offsets) VALUES (?, ?) "
                             "ON CONFLICT(member_id) DO UPDATE SET offsets = excluded.offsets",
                             (self.member_id, json.dumps(offsets)))
        else:
            self.con.execute("DELETE FROM agt_reminder WHERE member_id = ?", (self.member_id,))
        self._log("agt.reminder.set")
        return self.reminder()


# ---------------------------------------------------------------- Auswertung der Wehrführung
def summary(con, year):
    """Je aktiver Person Minuten und Anzahl im Jahr (nach Art), G26.3 gültig bis (mit Stand von Nachweis und Bestätigung) und
    `carrier` (Geräteträger: Eintrag im Jahr oder G26.3 zu irgendeinem Zeitpunkt des Jahres gültig – Grundlage der
    jährlichen Pflichtübungen, siehe `requirements`). Keine Einzeleinträge, Drücke, Orte oder Notizen."""
    people = {r["id"]: {"id": r["id"], "name": r["name"], "linked": bool(r["email"]),
                        "kinds": {k: {"count": 0, "minutes": 0} for k in KINDS}, "minutes": 0, "valid_until": None,
                        "has_file": False, "confirmed": False, "carrier": False}
              for r in con.execute("SELECT id, name, email FROM member WHERE active = 1 ORDER BY name")}
    for r in con.execute("SELECT member_id, kind, COUNT(*) AS n, SUM(duration_min) AS m FROM agt_entry "
                         "WHERE substr(started_at, 1, 4) = ? GROUP BY member_id, kind", (f"{year:04d}",)):
        person = people.get(r["member_id"])
        if person:
            person["kinds"][r["kind"]] = {"count": r["n"], "minutes": r["m"] or 0}
            person["minutes"] += r["m"] or 0
            person["carrier"] = True
    for r in con.execute(
            "SELECT m.member_id, m.examined_on, m.valid_until, m.confirmed_by IS NOT NULL AS confirmed, "
            "EXISTS (SELECT 1 FROM agt_medical_file f WHERE f.medical_id = m.id) AS has_file "
            "FROM agt_medical m ORDER BY m.valid_until, m.id"):
        person = people.get(r["member_id"])
        if person:                                      # aufsteigend: die jüngste Untersuchung gewinnt
            person.update(valid_until=r["valid_until"], has_file=bool(r["has_file"]), confirmed=bool(r["confirmed"]))
            if r["examined_on"] <= f"{year:04d}-12-31" and r["valid_until"] >= f"{year:04d}-01-01":
                person["carrier"] = True
    return list(people.values())


def summary_years(con):
    """Jahre mit Einträgen (nur Jahreszahlen) und das laufende Jahr, neueste zuerst."""
    years = {int(r["y"]) for r in con.execute("SELECT DISTINCT substr(started_at, 1, 4) AS y FROM agt_entry")}
    return sorted(years | {dt.date.today().year}, reverse=True)


def reminder_candidates(con):
    """Personen mit Erinnerungswunsch, aktiver E-Mail und letzter G26.3 -> [(member_id, email, valid_until, offsets)]."""
    rows = con.execute(
        "SELECT m.id, m.email, r.offsets, (SELECT MAX(valid_until) FROM agt_medical WHERE member_id = m.id) AS valid_until "
        "FROM agt_reminder r JOIN member m ON m.id = r.member_id WHERE m.active = 1 AND m.email IS NOT NULL")
    return [(r["id"], r["email"], r["valid_until"], json.loads(r["offsets"])) for r in rows if r["valid_until"]]


def integrity(con):
    """Nur Zahlen für die Prüfansicht der Superadmins (keine Inhalte, keine Zuordnung von Daten zu Personen) plus die
    E-Mail-Adressen der aktiven Personen im Stamm für den Abgleich mit den Zuordnungen (werden nicht ausgegeben)."""
    one = lambda sql: con.execute(sql).fetchone()[0]          # noqa: E731
    return {"members": one("SELECT COUNT(*) FROM member WHERE active = 1"),
            "persons_with_data": one("SELECT COUNT(*) FROM (SELECT member_id FROM agt_entry UNION SELECT member_id FROM agt_medical)"),
            "entries": one("SELECT COUNT(*) FROM agt_entry"), "medical": one("SELECT COUNT(*) FROM agt_medical"),
            "reminders": one("SELECT COUNT(*) FROM agt_reminder"),
            "emails": [r[0] for r in con.execute("SELECT lower(email) FROM member WHERE active = 1 AND email IS NOT NULL")]}


def recent_audit(con, limit=20):
    """Letzte Vermerke des Zugriffsprotokolls über Zugriffe der Wehrführung und Prüfungen: wer, was, wann. Eigene Einträge
    der Personen (wer pflegt Daten) bleiben außen vor."""
    return [{"email": r["email"], "action": r["action"], "at": r["at"]} for r in con.execute(
        "SELECT email, action, at FROM agt_audit WHERE action IN ('agt.summary.view', 'agt.check.view', 'agt.transfer.in', "
        "'agt.transfer.out', 'agt.admin.list', 'agt.admin.view', 'agt.cosign.view', 'agt.cosign.sign', "
        "'agt.cosign.unsign', 'agt.person.view', 'agt.medical.confirm', 'agt.medical.unconfirm') "
        "OR action LIKE 'agt.lead.%' ORDER BY id DESC LIMIT ?", (limit,))]


def people_list(con):
    """Aktive Personen einer Wehr mit Zahl der Einträge und Ablauf der G26.3 – nur für die Einsicht der Superadmins."""
    return [dict(r) for r in con.execute(
        "SELECT m.id, m.name, (SELECT COUNT(*) FROM agt_entry WHERE member_id = m.id) AS entries, "
        "(SELECT MAX(valid_until) FROM agt_medical WHERE member_id = m.id) AS valid_until FROM member m "
        "WHERE m.active = 1 ORDER BY m.name")]


# ---------------------------------------------------------------- Abzeichnung durch die Wehrführung
def signer_name(con, email):
    """Name der abzeichnenden Person: aus dem Personenstamm (E-Mail), sonst die Adresse selbst."""
    row = con.execute("SELECT name FROM member WHERE lower(email) = ? AND active = 1", ((email or "").strip().lower(),)).fetchone()
    return row["name"] if row else (email or "lokal")


def cosign_list(con, year):
    """Einträge aller aktiven Personen im Jahr zum Abzeichnen (ohne Notizen), mit Stand der Abzeichnung; ungeprüfte zuerst."""
    rows = con.execute(
        "SELECT e.id, e.member_id, m.name AS person, e.kind, e.started_at, e.duration_min, e.place, e.keyword, e.start_bar, "
        "e.end_bar, e.external, e.organisation, e.revision, c.revision AS signed_revision, c.name AS signer, c.at AS signed_at "
        "FROM agt_entry e JOIN member m ON m.id = e.member_id LEFT JOIN agt_cosign c ON c.entry_id = e.id "
        "WHERE m.active = 1 AND substr(e.started_at, 1, 4) = ? ORDER BY e.started_at DESC, e.id DESC", (f"{year:04d}",))
    result = []
    for r in rows:
        item = {k: r[k] for k in ("id", "person", "kind", "started_at", "duration_min", "place", "keyword", "start_bar",
                                  "end_bar", "organisation", "revision")}
        item["external"] = bool(r["external"])
        item["cosign"] = {"name": r["signer"], "at": r["signed_at"], "valid": r["signed_revision"] == r["revision"]} \
            if r["signer"] else None
        result.append(item)
    result.sort(key=lambda i: bool(i["cosign"] and i["cosign"]["valid"]))        # offene zuerst (stabil: neueste oben)
    return result


def cosign(con, entry_id, revision, email):
    """Eintrag in der geprüften Revision abzeichnen (eine bestehende Abzeichnung wird ersetzt). Eigene Einträge zeichnet
    niemand selbst ab."""
    row = con.execute("SELECT member_id, revision FROM agt_entry WHERE id = ?", (entry_id,)).fetchone()
    if not row:
        raise NotFound
    if member_for(con, email) == row["member_id"]:
        raise ValueError("Eigene Einträge kannst du nicht selbst abzeichnen.")
    if row["revision"] != revision:
        raise Stale("Der Eintrag wurde inzwischen geändert. Bitte neu laden, prüfen und erneut abzeichnen.")
    con.execute("INSERT INTO agt_cosign (entry_id, member_id, revision, name, email) VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT(entry_id) DO UPDATE SET revision = excluded.revision, name = excluded.name, "
                "email = excluded.email, at = datetime('now', 'localtime')",
                (entry_id, row["member_id"], revision, signer_name(con, email), (email or "lokal")))
    audit(con, email, "agt.cosign.sign", row["member_id"])


def uncosign(con, entry_id, email):
    row = con.execute("SELECT member_id FROM agt_cosign WHERE entry_id = ?", (entry_id,)).fetchone()
    if not row:
        raise NotFound
    con.execute("DELETE FROM agt_cosign WHERE entry_id = ?", (entry_id,))
    audit(con, email, "agt.cosign.unsign", row["member_id"])


def person_detail(con, member_id, year, email):
    """Nachhalten durch die Wehrführung: alle Einträge einer aktiven Person im Jahr (ohne Notizen, mit Stand der
    Abzeichnung) und ihre G26.3-Nachweise. Jeder Abruf wird mit Person protokolliert."""
    row = con.execute("SELECT name FROM member WHERE id = ? AND active = 1", (member_id,)).fetchone()
    if not row:
        raise NotFound
    own = Own(con, member_id, email)
    audit(con, email, "agt.person.view", member_id)
    entries = own.entries(year)
    for e in entries:
        e.pop("notes", None)
    return {"id": member_id, "name": row["name"], "year": year, "entries": entries, "totals": own.totals(year),
            "medical": own.medical(), "years": own.years()}


# ---------------------------------------------------------------- Erfassen für andere Personen (Führungskräfte)
def lead_own(con, member_id, email):
    """Die Atemschutz-Daten einer aktiven Person, bearbeitet von einer Führungskraft (Recht `agt.evaluate`, vom Aufrufer
    geprüft): Einträge und G26.3-Nachweise anlegen, ändern, löschen. Alles läuft über `Own` dieser Person und steht als
    `agt.lead.…` im Protokoll; Notizen bleiben unsichtbar und unverändert."""
    if not con.execute("SELECT 1 FROM member WHERE id = ? AND active = 1", (member_id,)).fetchone():
        raise NotFound
    return Own(con, member_id, email, lead=True)


def exercise_sheet(con, fields, member_ids, email, sign=False):
    """Formblatt: eine Übung (oder ein Einsatz) mit den Teilnehmenden einer Liste – für jede Person entsteht derselbe Eintrag
    in ihrer Dokumentation. Wer denselben Eintrag (Art, Beginn, Dauer) schon hat, wird übersprungen. Mit `sign` zeichnet die
    Führungskraft die Einträge gleich ab (nie ihren eigenen). Alles oder nichts."""
    ids = list(dict.fromkeys(member_ids))
    if not ids:
        raise ValueError("Bitte mindestens eine Person wählen.")
    if len(ids) > MAX_SHEET:
        raise ValueError(f"Höchstens {MAX_SHEET} Personen je Formblatt.")
    fields = {**fields, "external": False, "organisation": None, "notes": None}
    clean = clean_entry(fields)
    me = member_for(con, email)
    created, skipped = [], []
    for member_id in ids:
        own = lead_own(con, member_id, email)
        name = con.execute("SELECT name FROM member WHERE id = ?", (member_id,)).fetchone()["name"]
        if own.has_entry(clean["kind"], clean["started_at"], clean["duration_min"]):
            skipped.append(name)
            continue
        entry = own.create(fields)
        if sign and member_id != me:
            cosign(con, entry["id"], entry["revision"], email)
        created.append(name)
    return {"created": created, "skipped": skipped}


def confirm_medical(con, member_id, medical_id, email):
    """Die Wehrführung bestätigt den G26.3-Nachweis (setzt das PDF der Bescheinigung voraus). Den eigenen Nachweis
    bestätigt niemand selbst."""
    if member_for(con, email) == member_id:
        raise ValueError("Den eigenen Nachweis bestätigt jemand anderes aus der Wehrführung.")
    if not con.execute("SELECT 1 FROM agt_medical_file WHERE medical_id = ? AND member_id = ?",
                       (medical_id, member_id)).fetchone():
        raise ValueError("Ohne PDF der Bescheinigung kann der Nachweis nicht bestätigt werden.")
    con.execute("UPDATE agt_medical SET confirmed_by = ?, confirmed_at = datetime('now', 'localtime') "
                "WHERE id = ? AND member_id = ?", (signer_name(con, email), medical_id, member_id))
    audit(con, email, "agt.medical.confirm", member_id)


def unconfirm_medical(con, member_id, medical_id, email):
    if con.execute("UPDATE agt_medical SET confirmed_by = NULL, confirmed_at = NULL WHERE id = ? AND member_id = ?",
                   (medical_id, member_id)).rowcount != 1:
        raise NotFound
    audit(con, email, "agt.medical.unconfirm", member_id)
