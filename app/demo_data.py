# -*- coding: utf-8 -*-
"""
Demo-Daten mit Einsätzen, Übungen und Atemschutz für die öffentliche Demo (`python -m app.demo --data`).

Alles ist erfunden. Zwei Teile:
  1. Viele zufällige, aber nachvollziehbare Einsätze (gleiche Eingaben liefern dieselben Daten) für zwei Jahre,
     damit jede Auswertung, jeder Filter und der Vorjahresvergleich gefüllt sind.
  2. Gezielte Testfälle (`CASES`): je ein Einsatz pro Funktion bzw. Sonderfall (Bedarfsplan früh/spät, Abbruchgründe,
     Brandmeldeanlagen, Atemschutz, Brandverlauf, Verletzte, unvollständige Daten, wehrübergreifende Einsätze mit
     Abweichungen und Kostenersatz …). Sie tragen im Dateinamen „Testfall-<Kennung>“; die Liste steht in docs/demo_testfaelle.md.

Dazu kommen Übungsdienste (mit CSA-Belastungsübung und QR-Anmeldung), die persönliche Atemschutz-Dokumentation mit
G26.3, Abzeichnungen und Erinnerung sowie Stammdatensätze, Hinweise und eine weitergegebene Berichts-PDF in der Zentrale.
Die Übungen fließen wie im Betrieb nie in die Einsatzauswertungen ein.
"""
import datetime as dt
import hashlib
import json
import random

from app import atemschutz, db, domain, names, records, store, tenancy, trainings
from app.demo import VG_SLUG, WEHREN
from app.timeutil import to_iso

DEMO_EMAIL = "demo@demo.invalid"
DEMO_PDF_TEXT = b"BT /F1 14 Tf 20 60 Td (Demo: Bescheinigung G26.3 - keine Bedenken) Tj ET"
# Kleinstes gültiges PDF für die Demo-Nachweise der G26.3 (erfundener Inhalt)
DEMO_PDF = (b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
            b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 120]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>endobj\n"
            b"4 0 obj<</Length " + str(len(DEMO_PDF_TEXT)).encode() + b">>stream\n" + DEMO_PDF_TEXT + b"\nendstream endobj\n"
            b"5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n")
DEMO_MEMBER = "Sample, Paul"          # Person, der die Atemschutz-Dokumentation des Demo-Kontos gehört
SEED = 20260101

FIRST_NAMES = ("Anna", "Ben", "Clara", "David", "Emma", "Felix", "Greta", "Hans", "Ida", "Jonas", "Klara", "Leon",
               "Mia", "Nico", "Olga", "Paul", "Rita", "Sven", "Tina", "Uwe")
LAST_NAMES = ("Probe", "Muster", "Sample", "Dummy", "Fiktiv", "Beispiel", "Test", "Demo", "Platzhalter", "Erfunden")
STREETS = ("Musterweg", "Beispielstraße", "Probegasse", "Demoallee", "Hauptstraße", "Am Sportplatz", "Bahnhofstraße",
           "Mühlenweg", "Kirchstraße", "Im Wiesengrund", "Lindenallee", "Römerstraße")
ROLES = ("Maschinist", "Gruppenführer", "Angriffstrupp", "Angriffstrupp", "Wassertrupp", "Wassertrupp", "Schlauchtrupp",
         "Schlauchtrupp", "Melder")
CREW = {"46": 6, "23": 3, "34": 3, "11": 2, "19": 5, "65": 2, "91": 1, "45": 6, "41": 6, "53": 3, "56": 3, "18": 2}
HOURS = (1, 1, 1, 1, 1, 1, 2, 3, 4, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 4, 3, 3, 2, 2)    # Gewicht je Uhrzeit
# Gewichtete Stichworte der Zufallseinsätze: (Stichwort, Stufe, Gewicht, Fahrzeuge, Dauer min–max)
KEYWORDS = (
    ("H1", "07", 9, (1, 1), (20, 60)), ("H1", "04", 3, (1, 1), (25, 70)), ("H1", "08", 4, (1, 1), (30, 90)),
    ("H1", "09", 3, (1, 2), (30, 80)), ("H1", "03", 2, (1, 1), (15, 45)), ("H2", "03", 5, (1, 2), (40, 110)),
    ("H2", "01", 3, (1, 1), (15, 40)), ("H2", "07", 2, (1, 2), (40, 120)), ("H3", "01", 1, (3, 4), (90, 200)),
    ("B1", "01", 4, (1, 1), (20, 50)), ("B1", "02", 3, (1, 2), (25, 80)), ("B1", "03", 2, (1, 2), (25, 60)),
    ("B1", "05", 2, (1, 2), (20, 50)), ("B2", "01", 3, (2, 3), (40, 100)), ("B2", "04", 3, (2, 2), (35, 80)),
    ("B2", "05", 2, (2, 3), (50, 130)), ("B2", "06", 3, (1, 2), (20, 50)), ("B2", "07", 11, (2, 2), (20, 75)),
    ("B2", "08", 2, (3, 3), (60, 150)), ("B3", "01", 1, (4, 5), (120, 330)), ("G1", "01", 4, (1, 1), (30, 90)),
    ("G1", "02", 2, (1, 1), (30, 80)), ("G2", "03", 2, (2, 2), (40, 100)), ("W1", "01", 1, (2, 3), (90, 240)),
    ("S1", "05", 1, (2, 3), (120, 300)), ("U2", "07", 4, (1, 2), (30, 100)), ("U2", "06", 2, (1, 2), (30, 90)),
    ("U1", "04", 3, (1, 1), (20, 60)))
ABORTS = ("Technischer Defekt (DIN VDE 0833-1)", "Täuschungsalarm", "Kein Schadenereignis festgestellt",
          "Einsatz nicht erforderlich", "In Bereitstellung")
TRAINING_TOPICS = (
    ("Löschangriff mit Wasserentnahme aus offenem Gewässer", "Löschangriff"), ("Technische Hilfeleistung: Verkehrsunfall", "Technische Hilfe"),
    ("Gerätekunde HLF 20", "Gerätekunde"), ("Funkübung und Digitalfunk", "Funk"), ("Menschenrettung und Absturzsicherung", "Menschenrettung"),
    ("Knoten, Stiche und Leinenarbeit", "Grundlagen"), ("Erste Hilfe und Reanimation", "Erste Hilfe"),
    ("Hydranten und Wasserversorgung über lange Wege", "Löschangriff"), ("Brandschutzerziehung", "Theorie"),
    ("Umgang mit der Drehleiter", "Gerätekunde"), ("Gefahrgut: erste Maßnahmen", "Gefahrgut"), ("Unfallverhütung und Sicherheit", "Theorie"))
KEYWORD_NAMES = {code: name for code, name, _ in domain.KEYWORD_CATALOG}


def at(day, hour, minute=0):
    return dt.datetime.combine(day, dt.time(hour, minute))


def clock(moment):
    return moment.strftime("%H:%M:%S")


def veh(sign, turnout, arrival, crew=None, deployed=1, agt=None, alert=0, release=0):
    """Fahrzeug eines Einsatzes: Ausrückdauer und Zeit bis zum Eintreffen in Minuten ab Einsatzbeginn (None = nicht
    ausgerückt bzw. nicht eingetroffen), Besatzung, deployed (1 eingesetzt, 0 nur bereit, None unbekannt),
    agt = Atemschutzgeräteträger (None unbekannt), alert = Minuten nach Beginn, release = Minuten vor dem Einsatzende frei."""
    return {"sign": sign, "turnout": turnout, "arrival": arrival, "crew": CREW[sign.split("/")[1]] if crew is None else crew,
            "deployed": deployed, "agt": agt, "alert": alert, "release": release}


# ---------------------------------------------------------------- Zufallseinsätze
class Generator:
    def __init__(self, rng, today):
        self.rng, self.today = rng, today
        self.counter = 0

    def next_ids(self):
        self.counter += 1
        return f"{self.today.year}{self.counter:06d}", f"9{self.today.year}{self.counter:05d}"

    def moment(self, year, months=None):
        """Zufälliger Beginn im Jahr (nie nach gestern), Uhrzeit nach Tagesgang."""
        first = dt.date(year, 1, 1)
        last = min(dt.date(year, 12, 31), self.today - dt.timedelta(days=1))
        days = (last - first).days
        while True:
            day = first + dt.timedelta(days=self.rng.randint(0, days))
            if months is None or day.month in months:
                break
        weight = 1.5 if day.weekday() >= 5 else 1.0
        if self.rng.random() > weight / 1.5:
            return self.moment(year, months)
        hour = self.rng.choices(range(24), HOURS)[0]
        return at(day, hour, self.rng.randint(0, 59)) + dt.timedelta(seconds=self.rng.randint(0, 59))

    def vehicles(self, fleet, count, start, place_far):
        """Fahrzeuge in der Reihenfolge der Fahrzeugliste mit Zeiten (nachts langsamer, selten zu spät)."""
        rng, night = self.rng, not 6 < start.hour < 18
        lead = rng.choice(fleet[:4])
        fleet = [lead] + [sign for sign in fleet if sign != lead]
        picked = []
        base = rng.randint(3, 5) + (1 if night else 0)
        for i, sign in enumerate(fleet[:count]):
            turnout = base + rng.randint(0, 1) + (i if i > 1 else 0)
            travel = rng.randint(2, 4) + (2 if place_far else 0) + (rng.randint(3, 6) if rng.random() < 0.08 else 0)
            picked.append(veh(sign, turnout, turnout + travel, crew=max(1, CREW[sign.split("/")[1]] + rng.randint(-1, 1)),
                              deployed=1 if rng.random() > 0.08 else 0, alert=0, release=rng.randint(0, 6)))
        return picked

    def incident(self, key, year, fleet, places, months=None):
        rng = self.rng
        code, sub, _, (low, high), (dmin, dmax) = rng.choices(KEYWORDS, [k[2] for k in KEYWORDS])[0] if months is None \
            else rng.choice([k for k in KEYWORDS if k[0][0] in "WU" or k[0] == "S1"])
        start = self.moment(year, months)
        place = rng.choice(places)
        vehicles = self.vehicles(fleet, rng.randint(low, high), start, place not in places[:5])
        if (code, sub) == ("B2", "07"):
            vehicles = vehicles[:2]
        agt = 0
        if code in ("B1", "B2", "B3") and (code, sub) != ("B2", "07") and rng.random() < 0.55:
            agt = rng.randint(1, 3)
            vehicles[0]["agt"] = agt
        name = KEYWORD_NAMES.get(f"{code}.{sub}", "Hilfeleistung")
        street = f"{rng.choice(STREETS)} {rng.randint(1, 60)}"
        spec = {"start": start, "keyword": code, "subcode": sub, "place": place, "description": f"{name} / {street}",
                "minutes": rng.randint(dmin, dmax), "vehicles": vehicles, "staff": rng.choice((0, 0, 1, 2, 3)),
                "agt_minutes": (12, 48)}
        if (code, sub) == ("B2", "07"):
            system, building = rng.choice((("4711", "Pflegeheim Sonnenhof"), ("0815", "Grundschule Am Park"),
                                           ("2205", "Gewerbehalle Nord"), ("3380", "Rathaus"), ("5521", "Kaufhaus Zentrum")))
            spec.update(alarm_system=system, building=building, description=f"BMA / {building}")
            if rng.random() < 0.6:
                spec["abort_reason"] = rng.choice(ABORTS[:2] + ABORTS[2:3])
        elif rng.random() < 0.05:
            spec["abort_reason"] = rng.choice(ABORTS[2:])
        if code in ("B1", "B2", "B3"):
            fire = (code, sub) not in (("B2", "07"), ("B1", "04"), ("B2", "06")) and not spec.get("abort_reason")
            if fire and rng.random() < 0.8:
                arrival = min(v["arrival"] for v in vehicles)
                controlled = arrival + rng.randint(6, 40)
                spec.update(tactic=rng.choice(("Innenangriff", "Außenangriff", "Innenangriff", "Brandbekämpfung mit Drehleiter")),
                            fire_controlled_at=start + dt.timedelta(minutes=controlled),
                            fire_out_at=start + dt.timedelta(minutes=min(spec["minutes"], controlled + rng.randint(10, 60))))
                if rng.random() < 0.15:
                    spec["fire_watch_until"] = start + dt.timedelta(minutes=spec["minutes"] + rng.randint(60, 300))
        if (code, sub) in (("H2", "03"), ("H3", "01"), ("B2", "08")) or rng.random() < 0.03:
            spec.update(injured=rng.choice((0, 1, 1, 2, 3)), rescued=rng.choice((0, 0, 1, 2)))
            if rng.random() < 0.08:
                spec["injured_firefighters"] = 1
        if (code, sub) == ("H1", "04"):
            spec["rescued_animals"] = rng.choice((1, 1, 2))
        return spec


# ---------------------------------------------------------------- Testfälle
def weekday_before(day, weekday):
    return day - dt.timedelta(days=(day.weekday() - weekday) % 7 or 7)


def cases(today):
    """Gezielte Testfälle: [(Wehr, Kennung, Titel, Einsatz)] – Wehr ist "m" (Musterstadt) oder "n" (Nebenhausen).
    Zeitpunkte im Vorjahr sind fest, die im laufenden Jahr hängen vom heutigen Tag ab (immer in der Vergangenheit)."""
    P = today.year - 1
    recent = lambda days, hour, minute=0: at(today - dt.timedelta(days=days), hour, minute)
    tuesday = at(weekday_before(dt.date(P, 5, 20), 1), 10, 15)
    wednesday = at(weekday_before(dt.date(P, 6, 11), 2), 2, 40)
    saturday = at(weekday_before(dt.date(P, 7, 20), 5), 14, 20)
    sunday = at(weekday_before(dt.date(P, 9, 14), 6), 3, 10)
    L = []

    def case(who, key, title, start, keyword, sub, place, vehicles, minutes=60, description=None, **extra):
        name = KEYWORD_NAMES.get(f"{keyword}.{sub}", "Einsatz")
        L.append((who, key, title, {"start": start, "keyword": keyword, "subcode": sub, "place": place, "vehicles": vehicles,
                                    "minutes": minutes, "description": description or f"{name} / Musterweg 3", **extra}))

    # Bedarfsplan: vier Zeitfenster
    case("m", "T01", "Bedarfsplan werktags tagsüber pünktlich", tuesday, "B2", "08", "Musterstadt",
         [veh("01/46", 4, 8), veh("01/23", 5, 9), veh("01/11", 5, 9, 2)], 95, agt_minutes=(15, 35))
    case("m", "T02", "Bedarfsplan werktags nachts pünktlich", wednesday, "B2", "01", "Musterstadt",
         [veh("01/46", 6, 9), veh("01/34", 7, 10)], 70)
    case("m", "T03", "Bedarfsplan Wochenende tagsüber", saturday, "H2", "03", "Musterstadt",
         [veh("01/46", 4, 7), veh("01/19", 5, 8, 4)], 85, injured=2)
    case("m", "T04", "Bedarfsplan Wochenende nachts", sunday, "B2", "05", "Musterstadt",
         [veh("01/46", 7, 11), veh("01/23", 8, 12)], 110, agt_minutes=(10, 30))
    case("m", "T05", "Feiertag (1. Weihnachtstag)", at(dt.date(P, 12, 25), 11, 30), "B2", "04", "Musterstadt",
         [veh("01/46", 5, 9), veh("01/23", 6, 10)], 55)
    case("m", "T06", "Zu spät: Eintreffen nach der Zeitgrenze", recent(40, 15, 5), "B2", "08", "Musterstadt",
         [veh("01/46", 7, 13), veh("01/23", 8, 14)], 75)
    case("m", "T07", "Zweite Zeitgrenze: Kräfte nach 10 und 15 Minuten", recent(35, 9, 40), "B2", "01", "Musterstadt",
         [veh("01/46", 4, 8, 6), veh("01/23", 6, 12, 3), veh("01/34", 8, 14, 3), veh("01/11", 9, 17, 2)], 80)
    case("m", "T08", "Einsatzbeginn kurz vor Mitternacht (Minuten über 24 Uhr)", at(dt.date(P, 3, 14), 23, 52), "B2", "05",
         "Musterstadt", [veh("01/46", 5, 11), veh("01/23", 6, 12)], 90)
    case("m", "T09", "Ohne Eintreffzeit (nicht in der Bedarfsplan-Quote)", recent(30, 20, 15), "B2", "08", "Musterstadt",
         [veh("01/46", 5, None), veh("01/23", 6, None)], 40, warnings=["Eintreffzeit nicht im Bericht"])
    case("m", "T10", "Abbruch vor dem Eintreffen gilt als rechtzeitig", recent(28, 4, 12), "B2", "08", "Musterstadt",
         [veh("01/46", 6, None, deployed=0)], 14, abort_reason="Kein Schadenereignis festgestellt")
    case("m", "T11", "Alarmstufe 1 zählt nicht zum Bedarfsplan", recent(26, 16, 30), "H1", "07", "Musterstadt",
         [veh("01/19", 4, 8, 3)], 35)
    case("m", "T12", "Alarmstufe 2 außerhalb des Plan-Orts (Ort Nebenhausen)", recent(24, 11, 10), "B2", "05", "Nebenhausen",
         [veh("01/46", 5, 12), veh("01/23", 6, 13)], 70)
    case("m", "T13", "Einsatzort „sonstige“ (Autobahn)", recent(22, 13, 45), "H3", "01", "Autobahn A99",
         [veh("01/46", 5, 14), veh("01/34", 6, 15), veh("01/11", 6, 15, 2)], 150, injured=3, rescued=1)
    case("m", "T14", "Lange Ausrückdauer nachts", recent(20, 3, 25), "B2", "06", "Musterstadt",
         [veh("01/46", 11, 15)], 35)
    case("m", "T15", "Kräfteaufbau nach 5, 10 und 15 Minuten", recent(18, 17, 20), "B2", "08", "Musterstadt",
         [veh("01/46", 3, 4, 6), veh("01/23", 6, 9, 3), veh("01/34", 9, 14, 3), veh("01/19", 10, 15, 4)], 120,
         agt_minutes=(20, 40))
    # Belastung
    case("m", "T16", "Langer Großbrand (über sechs Stunden, fünf Fahrzeuge)", at(dt.date(P, 8, 9), 18, 5), "B3", "03",
         "Musterstadt", [veh("01/46", 4, 8, 6, agt=3), veh("01/23", 5, 9, 3, agt=2), veh("01/34", 5, 10, 3),
                         veh("01/11", 6, 11, 2), veh("01/65", 12, 20, 2)], 400, staff=4, agt_minutes=(15, 45),
         tactic="Außenangriff", fire_controlled_at=at(dt.date(P, 8, 9), 20, 10), fire_out_at=at(dt.date(P, 8, 10), 0, 30),
         fire_watch_until=at(dt.date(P, 8, 10), 6, 0), building="Industriehalle Gewerbepark")
    case("m", "T17", "Einsatz über Mitternacht hinaus", at(dt.date(P, 11, 3), 22, 30), "W", "1", "Musterstadt",
         [veh("01/46", 5, 10), veh("01/23", 6, 11)], 400, description="Hochwasser / Am Bach")
    L[-1][3].update(keyword="W1", subcode="01")
    first = recent(16, 14, 0)
    case("m", "T18", "Gleichzeitige Einsätze (Überschneidung), Teil 1", first, "B2", "01", "Musterstadt",
         [veh("01/46", 4, 8), veh("01/23", 5, 9)], 90)
    case("m", "T19", "Gleichzeitige Einsätze (Überschneidung), Teil 2", first + dt.timedelta(minutes=30), "H2", "03", "Musterstadt",
         [veh("01/19", 5, 9, 4), veh("01/65", 6, 11, 2)], 80)
    case("m", "T20", "Dauer über 24 Stunden (Plausibilitätshinweis)", at(dt.date(P, 10, 4), 20, 0), "W1", "01", "Musterstadt",
         [veh("01/46", 6, 12), veh("01/23", 7, 13)], 26 * 60,
         warnings=["Einsatzdauer über 24 Stunden – bitte prüfen"], description="Hochwasser / Uferstraße")
    # Datenvollständigkeit
    case("m", "T21", "Ohne Einsatzende", recent(60, 8, 30), "H1", "07", "Musterstadt", [veh("01/19", 4, 8, 3)], None,
         warnings=["Einsatzende nicht ermittelbar"])
    case("m", "T22", "Ohne Anwesenheitsliste", recent(58, 12, 0), "H2", "01", "Musterstadt", [veh("01/46", 4, 7)], 30,
         people="none", warnings=["Anwesenheitsliste leer"])
    case("m", "T23", "Ohne Einheitsführung", recent(56, 19, 40), "H1", "07", "Musterstadt", [veh("01/19", 5, 9, 3)], 40,
         leader=False, warnings=["Kein Einheitsführer im Bericht – Einheitsführung bitte manuell eintragen"])
    case("m", "T24", "Fahrzeug ohne Zeiten und Stärke", recent(54, 10, 0), "H1", "08", "Musterstadt",
         [veh("01/46", None, None, 0)], 50, people="none")
    case("m", "T25", "Ohne Einsatznummer", recent(52, 9, 0), "B1", "01", "Musterstadt", [veh("01/46", 4, 8)], 30, number=None,
         warnings=["Einsatzbericht-Nr. nicht erkannt"])
    case("m", "T26", "Altdaten ohne Berichtsdetails (Atemschutz, Einsatz, Bereitschaft unbekannt)", at(dt.date(P, 2, 6), 19, 10),
         "B2", "08", "Musterstadt", [veh("01/46", 5, 9, deployed=None, agt=None), veh("01/23", 6, 10, deployed=None, agt=None)],
         95, legacy=True)
    # Abbrüche
    case("m", "T27", "Abbruch: technischer Defekt der Anlage (Normangabe)", recent(50, 2, 15), "B2", "07", "Musterstadt",
         [veh("01/46", 6, 9), veh("01/23", 6, 9)], 25, abort_reason="Technischer Defekt (DIN VDE 0833-1)",
         alarm_system="4711", building="Pflegeheim Sonnenhof", description="BMA / Pflegeheim Sonnenhof")
    case("m", "T28", "Abbruch: Täuschungsalarm", recent(48, 22, 5), "B2", "07", "Musterstadt",
         [veh("01/46", 6, 10), veh("01/23", 6, 10)], 22, abort_reason="Täuschungsalarm (Nebel)",
         alarm_system="0815", building="Grundschule Am Park", description="BMA / Grundschule Am Park")
    case("m", "T29", "Abbruch: kein Schadenereignis", recent(46, 15, 50), "B2", "01", "Nebenhausen",
         [veh("01/46", 5, 12)], 28, abort_reason="Kein Schadenereignis festgestellt")
    case("m", "T30", "Abbruch: Einsatz nicht erforderlich", recent(44, 7, 5), "H1", "07", "Musterstadt", [veh("01/19", 5, None, 3)],
         12, abort_reason="Einsatz nicht erforderlich – Einheit abbestellt")
    case("m", "T31", "Abbruch: in Bereitstellung", recent(42, 21, 10), "B3", "01", "Musterstadt",
         [veh("01/46", 5, 10, deployed=0), veh("01/23", 6, 11, deployed=0)], 95, abort_reason="Fahrzeuge in Bereitstellung")
    case("m", "T32", "Abbruch: sonstiger Grund", recent(41, 13, 25), "H2", "03", "Musterstadt", [veh("01/46", 5, 9)], 20,
         abort_reason="Einsatzstelle durch die Polizei übernommen")
    case("m", "T33", "Abbruch: Normangabe abgeschnitten (gleicher Grund wie T27)", recent(38, 3, 50), "B2", "07", "Musterstadt",
         [veh("01/46", 6, 10), veh("01/23", 6, 10)], 24, abort_reason="Technischer Defekt (DIN VDE 08",
         alarm_system="4711", building="Pflegeheim Sonnenhof", description="BMA / Pflegeheim Sonnenhof")
    # Brandmeldeanlagen
    for n, (system, building, abort, days) in enumerate((
            ("4711", "Pflegeheim Sonnenhof", "Technischer Defekt", 120), ("4711", "Pflegeheim Sonnenhof", "Täuschungsalarm", 110),
            ("4711", "Pflegeheim Sonnenhof", None, 100), ("0815", "Grundschule Am Park", "Technischer Defekt", 90),
            ("0815", "Grundschule Am Park", None, 80), (None, "Gewerbehalle Nord", "Technischer Defekt", 70),
            (None, "Gewerbehalle Nord", "Technischer Defekt", 64), (None, None, "Technischer Defekt", 62)), start=34):
        case("m", f"T{n}", "Brandmeldeanlage " + (f"Nr. {system}" if system else "ohne Nummer") + (f", {building}" if building else ", ohne Objekt"),
             recent(days, 5 + n % 14, 20), "B2", "07", "Musterstadt", [veh("01/46", 5, 9), veh("01/23", 6, 10)], 30 + n,
             abort_reason=abort, alarm_system=system, building=building,
             description=f"BMA / {building or 'unbekanntes Objekt'}")
    case("m", "T42", "Echter Brand an einer Brandmeldeanlage (B2.01 mit Anlagennummer)", recent(33, 14, 12), "B2", "01", "Musterstadt",
         [veh("01/46", 4, 8, agt=2), veh("01/23", 5, 9), veh("01/34", 6, 11)], 105, alarm_system="4711", building="Pflegeheim Sonnenhof",
         tactic="Innenangriff", fire_controlled_at=recent(33, 14, 41), fire_out_at=recent(33, 15, 5), rescued=4, injured=1,
         agt_minutes=(18, 30))
    # Fahrzeuge
    case("m", "T43", "Fahrzeug nur zur Bereitstellung (nicht abgerechnet)", recent(31, 12, 15), "B2", "08", "Musterstadt",
         [veh("01/46", 4, 8, agt=2), veh("01/23", 5, 9, 3), veh("01/34", 6, 12, 3, deployed=0)], 90, agt_minutes=(14, 33),
         tactic="Innenangriff", fire_controlled_at=recent(31, 12, 41), fire_out_at=recent(31, 13, 20))
    case("m", "T44", "Fahrzeug alarmiert, aber nicht ausgerückt", recent(29, 18, 5), "B2", "01", "Musterstadt",
         [veh("01/46", 4, 8), veh("01/65", None, None, 0, deployed=0)], 60)
    case("m", "T45", "Fahrzeug über Mitternacht im Einsatz", at(dt.date(P, 6, 21), 23, 40), "G2", "03", "Musterstadt",
         [veh("01/46", 5, 9), veh("01/11", 6, 10, 2)], 95, description="Gasgeruch / Bahnhofstraße 4")
    # Atemschutz
    case("m", "T46", "Atemschutz: drei Träger, lange Einsatzzeit unter Atemschutz", at(dt.date(P, 10, 18), 20, 35), "B2", "08",
         "Musterstadt", [veh("01/46", 4, 8, agt=2), veh("01/23", 5, 9, 3, agt=1), veh("01/34", 6, 11)], 135,
         agt_minutes=(20, 48), tactic="Innenangriff", fire_controlled_at=at(dt.date(P, 10, 18), 21, 5),
         fire_out_at=at(dt.date(P, 10, 18), 21, 50), rescued=1, injured=1)
    case("m", "T47", "Atemschutz: ausdrücklich keiner eingesetzt", recent(27, 10, 45), "B2", "04", "Musterstadt",
         [veh("01/46", 4, 8, agt=0), veh("01/23", 5, 9, agt=0)], 45, tactic="Außenangriff")
    # Brandverlauf
    case("m", "T48", "Brand: Innenangriff, schnell unter Kontrolle", recent(25, 6, 50), "B2", "08", "Musterstadt",
         [veh("01/46", 4, 7, agt=3), veh("01/23", 5, 8, 3, agt=1), veh("01/34", 6, 10)], 110, tactic="Innenangriff",
         fire_controlled_at=recent(25, 7, 12), fire_out_at=recent(25, 7, 55), rescued=2, injured=1, agt_minutes=(15, 38))
    case("m", "T49", "Brand: Außenangriff mit Brandwache", recent(23, 22, 40), "B3", "01", "Musterstadt",
         [veh("01/46", 5, 9, agt=2), veh("01/23", 6, 10, agt=2), veh("01/34", 6, 11), veh("01/11", 7, 12, 2)], 190,
         tactic="Außenangriff", fire_controlled_at=recent(23, 23, 50), fire_out_at=recent(24, 1, 20),
         fire_watch_until=recent(24, 7, 30), building="Scheune Hinterhof", agt_minutes=(10, 30), staff=3, injured_firefighters=1)
    case("m", "T50", "Brand ohne Zeitangaben („Brand unter Kontrolle“ fehlt)", recent(21, 19, 15), "B2", "05", "Musterstadt",
         [veh("01/46", 4, 8), veh("01/23", 5, 9)], 70, tactic="Außenangriff")
    case("m", "T51", "Brandnachschau (zählt nicht zum Brandverlauf)", recent(19, 8, 40), "B1", "04", "Musterstadt", [veh("01/19", 4, 8, 3)], 40)
    case("m", "T52", "Brandsicherheitswache", recent(15, 19, 0), "S1", "00", "Musterstadt", [veh("01/46", 3, 5, 4, release=0)], 240,
         description="BSW / Stadthalle", building="Stadthalle", warnings=["Brandsicherheitswache: Stärke bitte prüfen"])
    # Personen
    case("m", "T53", "Menschenrettung: gerettete und verletzte Personen", recent(14, 3, 20), "B2", "09", "Musterstadt",
         [veh("01/46", 5, 8, agt=3), veh("01/23", 6, 9, 3, agt=2), veh("01/34", 6, 10)], 130, rescued=3, injured=2,
         tactic="Innenangriff", fire_controlled_at=recent(14, 3, 50), fire_out_at=recent(14, 4, 40), agt_minutes=(12, 34))
    case("m", "T54", "Tierrettung", recent(13, 16, 10), "H1", "05", "Musterstadt", [veh("01/19", 4, 9, 3)], 55, rescued_animals=2)
    case("m", "T55", "Schwerer Unfall mit Toten und verletzter Einsatzkraft", recent(12, 6, 35), "H3", "01", "Autobahn A99",
         [veh("01/46", 5, 13), veh("01/34", 6, 14), veh("01/11", 6, 15, 2)], 210, injured=4, injured_firefighters=1, deceased=1,
         rescued=2)
    case("m", "T56", "Leichenbergung", recent(11, 9, 0), "H2", "02", "Musterstadt", [veh("01/46", 5, 9)], 60, deceased=1)
    case("m", "T57", "Verletzte ausdrücklich null (nicht „nicht angegeben“)", recent(10, 12, 0), "H2", "03", "Musterstadt",
         [veh("01/46", 4, 8)], 45, injured=0, rescued=0, deceased=0)
    case("m", "T58", "Nachteinsatz am Wochenende", at(weekday_before(today - dt.timedelta(days=7), 5), 2, 15), "H2", "03",
         "Musterstadt", [veh("01/46", 7, 12), veh("01/19", 8, 13, 4)], 100, injured=1)
    case("m", "T59", "Von Hand erfasst und nachbearbeitet", recent(9, 17, 0), "H1", "07", "Musterstadt", [veh("01/19", 5, 9, 3)], 45,
         source="manual", manual_fields=["description", "place", "unit_leader"], revision=3)
    case("m", "T60", "Mehrere Hinweise aus dem Einlesen", recent(8, 11, 0), "H2", "07", "Musterstadt",
         [veh("01/46", 4, 8), veh("01/65", 20, None, 2)], 80,
         warnings=["01/65 als Ersatz für 01/19 eingetragen", "Nr. im PDF (61) weicht vom Dateinamen (16) ab",
                   "Einsatzende liegt vor Einsatzbeginn – Datum im Bericht prüfen"])
    # Nebenhausen
    case("n", "T61", "Nebenhausen: Bedarfsplan im eigenen Ort pünktlich", recent(32, 10, 20), "B2", "05", "Nebenhausen",
         [veh("02/45", 4, 8), veh("02/41", 5, 9)], 75)
    case("n", "T62", "Nebenhausen: zu spät (Fahrzeug ohne Besatzung nachts)", recent(30, 1, 40), "B2", "01", "Nebenhausen",
         [veh("02/45", 9, 16), veh("02/41", 10, 17)], 70)
    case("n", "T63", "Nebenhausen: Gerätewagen Atemschutz und Messtechnik", recent(27, 14, 10), "G2", "03", "Nebenhausen",
         [veh("02/45", 4, 8, agt=2), veh("02/56", 6, 11, 3, agt=2), veh("02/53", 7, 12)], 120, agt_minutes=(15, 40))
    case("n", "T64", "Nebenhausen: Absicherung / Unterstützung (Stufe 1)", recent(25, 18, 30), "H1", "02", "Nebenhausen",
         [veh("02/18", 3, 6, 2)], 45)
    return L


def shared_cases(today):
    """Wehrübergreifende Einsätze: [(Kennung, Titel, Einsatz Musterstadt oder None, Einsatz Nebenhausen oder None,
    Besonderheit der Stammdaten)]. Beide Wehren führen denselben Stammdatensatz und dieselbe Leitstellennummer."""
    recent = lambda days, hour, minute=0: at(today - dt.timedelta(days=days), hour, minute)
    out = []

    def pair(key, title, start, keyword, sub, place, m, n, minutes=90, quirk=None, description=None, **extra):
        name = KEYWORD_NAMES.get(f"{keyword}.{sub}", "Einsatz")
        base = {"start": start, "keyword": keyword, "subcode": sub, "place": place, "minutes": minutes,
                "description": description or f"{name} / Beispielstraße 8", **extra}
        out.append((key, title, {**base, "vehicles": m} if m else None, {**base, "vehicles": n} if n else None, quirk))

    pair("S01", "Wehrübergreifend, beide Berichte stimmen überein", recent(70, 15, 10), "B2", "08", "Nebenhausen",
         [veh("01/46", 5, 14), veh("01/34", 6, 15, 3)], [veh("02/45", 4, 8, agt=2), veh("02/41", 5, 9)], 105, tactic="Innenangriff",
         fire_controlled_at=recent(70, 15, 40), fire_out_at=recent(70, 16, 20), agt_minutes=(15, 35))
    pair("S02", "Wehrübergreifend, Bericht der Nebenhausener Wehr fehlt (Prüfprotokoll)", recent(68, 20, 5), "B2", "05", "Nebenhausen",
         [veh("01/46", 5, 13), veh("01/23", 6, 14)], [veh("02/45", 4, 8), veh("02/41", 5, 9)], 85, quirk="missing_n")
    pair("S03", "Wehrübergreifend, Stärke und Zeit weichen vom Stammdatensatz ab", recent(66, 7, 25), "H2", "03", "Musterstadt",
         [veh("01/46", 4, 8), veh("01/19", 5, 9, 4)], [veh("02/45", 6, 12)], 75, quirk="deviation")
    pair("S04", "Wehrübergreifend, Stichwort im Bericht weicht vom Stammdatensatz ab", recent(64, 13, 50), "H1", "09", "Musterstadt",
         [veh("01/19", 4, 8, 3)], [veh("02/18", 5, 10, 2)], 60, quirk="keyword")
    pair("S05", "Wehrübergreifend, Bericht einer Wehr noch ohne Anwesenheit", recent(62, 22, 30), "B2", "01", "Musterstadt",
         [veh("01/46", 5, 9), veh("01/23", 6, 10)], [veh("02/45", 6, 12)], 65, people_n="none")
    pair("S06", "Wehrübergreifender Fehlalarm (Kostenersatz mit Pauschale)", recent(60, 3, 45), "B2", "07", "Musterstadt",
         [veh("01/46", 5, 9, release=10), veh("01/23", 5, 9), veh("01/34", 6, 10, 3)],
         [veh("02/45", 6, 13, release=10), veh("02/41", 6, 13)], 150, abort_reason="Technischer Defekt (DIN VDE 0833-1)",
         alarm_system="5521", building="Kaufhaus Zentrum", description="BMA / Kaufhaus Zentrum")
    pair("S07", "Wehrübergreifende Brandsicherheitswache (Kostenersatz)", recent(58, 18, 0), "S1", "00", "Musterstadt",
         [veh("01/46", 3, 5, 4)], [veh("02/41", 4, 8, 4)], 300, description="BSW / Stadthalle", building="Stadthalle")
    pair("S08", "Wehrübergreifender Großbrand mit überörtlicher Hilfe", recent(56, 1, 20), "B3", "01", "Musterstadt",
         [veh("01/46", 4, 8, agt=2), veh("01/23", 5, 9, agt=2), veh("01/34", 6, 10), veh("01/11", 6, 11, 2)],
         [veh("02/45", 6, 14, agt=2), veh("02/41", 7, 15), veh("02/56", 9, 18, 3, agt=1)], 280,
         tactic="Außenangriff", fire_controlled_at=recent(56, 2, 40), fire_out_at=recent(56, 5, 10), rescued=2, injured=3,
         agt_minutes=(15, 42), building="Gasthaus Zur Linde", fire_watch_until=recent(56, 10, 0))
    pair("S09", "Nur Leitstellennummer gemeinsam (Altdaten ohne BKS-Stammdatensatz)", recent(54, 11, 15), "H2", "07", "Nebenhausen",
         [veh("01/46", 5, 14)], [veh("02/45", 4, 8)], 70, quirk="dispatch_only")
    return out


def catalog(today):
    """[(Kennung, Titel)] aller Testfälle – Grundlage von docs/demo_testfaelle.md."""
    return [(key, title) for _, key, title, _ in cases(today)] + [(key, title) for key, title, *_ in shared_cases(today)]


# ---------------------------------------------------------------- Schreiben
class Writer:
    def __init__(self, central, vg_id, tenants, rng, today):
        self.central, self.vg_id, self.tenants, self.rng, self.today = central, vg_id, tenants, rng, today
        self.gen = Generator(rng, today)

    # -- Personen
    def extend_members(self, tenant, count=16):
        rng, used = random.Random(tenant["slug"]), set()
        with db.connection(tenancy.tenant_path(tenant["slug"])) as con:
            used = {r["name"] for r in con.execute("SELECT name FROM member")}
            order = con.execute("SELECT COALESCE(MAX(sort_order), 0) FROM member").fetchone()[0]
            added = 0
            while added < count:
                last, first = rng.choice(LAST_NAMES), rng.choice(FIRST_NAMES)
                name = f"{last}, {first}"
                if name in used:
                    continue
                used.add(name)
                order += 1
                added += 1
                con.execute("INSERT INTO member (name, last_name, first_name, sort_order) VALUES (?,?,?,?)", (name, last, first, order))

    def members(self, tenant):
        with db.connection(tenancy.tenant_path(tenant["slug"])) as con:
            rows = [dict(r) for r in con.execute("SELECT id, name, last_name, first_name FROM member ORDER BY sort_order")]
        rng = random.Random(tenant["slug"] + "w")
        for i, m in enumerate(rows):
            m["weight"] = (1 / (i + 1) ** 0.45) * rng.uniform(0.5, 1.5)
            m["agt_ok"] = i < 10                                  # die ersten zehn sind Atemschutzgeräteträger
        # zwei Ausgeschiedene (nur bis Mitte Vorjahr dabei), zwei Neue (erst ab diesem Jahr)
        for i in (len(rows) - 3, len(rows) - 5):
            rows[i]["leaver"] = dt.datetime(self.today.year - 1, 7, 1)
        for i in (len(rows) - 1, len(rows) - 2):
            rows[i]["joined"] = dt.datetime(self.today.year, 3, 1)
        return rows

    @staticmethod
    def pick(members, rng, count, at_time, taken=(), only_agt=False):
        pool = [m for m in members if m["id"] not in taken and not (only_agt and not m["agt_ok"])
                and not (m.get("leaver") and at_time >= m["leaver"]) and not (m.get("joined") and at_time < m["joined"])]
        picked = []
        while pool and len(picked) < count:
            choice = rng.choices(pool, [m["weight"] for m in pool])[0]
            picked.append(choice)
            pool.remove(choice)
        return picked

    # -- Einsatz schreiben
    def write(self, con, tenant, members, spec, number):
        rng = random.Random(f"{tenant['slug']}-{spec['start']:%Y%m%d%H%M%S}-{number}")
        start, minutes = spec["start"], spec.get("minutes")
        end = start + dt.timedelta(minutes=minutes) if minutes is not None else None
        cfg = tenant["config"]
        names_by_sign = {v.call_sign: v.name for v in cfg.fleet}
        fields = {"number": number, "started_at": to_iso(start), "ended_at": to_iso(end) if end else None,
                  "keyword": spec["keyword"], "subcode": spec["subcode"], "description": spec["description"],
                  "place": spec["place"], "unit_leader": "", "station_staff": 0,
                  "dispatch_number": spec["dispatch_number"],
                  "abort_reason": spec.get("abort_reason"), "building": spec.get("building"),
                  "alarm_system": spec.get("alarm_system"), "tactic": spec.get("tactic")}
        for name in ("fire_controlled_at", "fire_out_at", "fire_watch_until"):
            fields[name] = to_iso(spec[name]) if spec.get(name) else None
        for name in store.OPTIONAL_COUNTS:
            fields[name] = spec.get(name)
        legacy = spec.get("legacy")
        if legacy:      # Altdaten: keine Angaben aus den neueren Berichtsfeldern
            fields.update(building=None, alarm_system=None, tactic=None)
        fields.update(bks_report_id=spec["bks_report_id"], bks_record_id=spec.get("bks_record_id"))
        # Beteiligte: Besatzung der Fahrzeuge in Reihenfolge, davon Atemschutzträger zuerst aus dem Kreis der Geräteträger
        crew_rows, taken = [], set()
        vehicles = spec["vehicles"]
        for v in vehicles:
            carriers = self.pick(members, rng, v["agt"] or 0, start, taken, only_agt=True) if v["agt"] else []
            taken |= {m["id"] for m in carriers}
            others = self.pick(members, rng, max(0, (v["crew"] or 0) - len(carriers)), start, taken)
            taken |= {m["id"] for m in others}
            persons = [(m, True) for m in carriers] + [(m, False) for m in others]
            for n, (m, with_gear) in enumerate(persons):
                role = ROLES[n % len(ROLES)] if n else "Maschinist"
                crew_rows.append((m, role, v["sign"], with_gear))
        staff = self.pick(members, rng, spec.get("staff", 0), start, taken)
        no_people = spec.get("people") == "none"
        if crew_rows and spec.get("leader", True) and not no_people:
            m, _, sign, gear = crew_rows[0]
            crew_rows[0] = (m, "Einheitsführer", sign, gear)
            fields["unit_leader"] = names.short_name(m["first_name"], m["last_name"])
        fields["station_staff"] = 0 if no_people else len(staff)
        warnings = list(spec.get("warnings", ()))
        incident_id = store.create_incident(
            con, fields, source=spec.get("source", "bks_xlsx" if (number or 0) % 3 == 0 else "pdf"),
            filename=spec.get("filename") or f"{(number or 0):03d}-{start:%y}_{spec['keyword']}.{spec['subcode']}.pdf",
            warnings=warnings, modified_by=None)
        if spec.get("revision") or spec.get("manual_fields"):
            con.execute("UPDATE incident SET revision = ?, manual_fields = ?, modified = ?, modified_by = ? WHERE id = ?",
                        (spec.get("revision", 0), json.dumps(spec.get("manual_fields", [])), to_iso(start + dt.timedelta(days=1)),
                         "wehrfuehrer@demo.invalid", incident_id))
        for v in vehicles:
            first = start + dt.timedelta(minutes=v["alert"])
            moved = v["turnout"] is not None
            finish = end - dt.timedelta(minutes=v["release"]) if end and moved else None
            store.add_vehicle(
                con, incident_id, v["sign"], names_by_sign[v["sign"]], v["crew"] if moved else 0,
                clock(start + dt.timedelta(minutes=v["turnout"])) if moved else None,
                clock(start + dt.timedelta(minutes=v["arrival"])) if v["arrival"] is not None else None,
                alerted=None if legacy and v["turnout"] is None else clock(first),
                finished=clock(finish) if finish else None,
                deployed=None if legacy else v["deployed"], respiratory=None if legacy else v["agt"])
        if not no_people:
            low, high = spec.get("agt_minutes", (15, 40))
            for m, role, sign, gear in crew_rows:
                gear_known = any(v["agt"] is not None for v in vehicles) and not legacy
                agt = (1 if gear else 0) if gear_known else None
                store.add_attendance(con, incident_id, m["id"], role, sign, agt=agt,
                                     agt_min=rng.randint(low, high) if agt else None)
            for m in staff:
                store.add_attendance(con, incident_id, m["id"], "Gerätehaus", None)
        return incident_id


# ---------------------------------------------------------------- Zentrale: Stammdatensätze, Verzeichnis, Hinweise
MINIMAL_PDF = (b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
               b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 120]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>endobj\n"
               b"4 0 obj<</Length 66>>stream\nBT /F1 14 Tf 20 60 Td (Demo-Bericht, erfunden) Tj ET\nendstream\nendobj\n"
               b"5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj\ntrailer<</Root 1 0 R/Size 6>>\n%%EOF\n")


def master_vehicles(spec, cfg):
    """Fahrzeuge eines Einsatzes in der Form des Stammdatensatzes (Zeiten der Leitstelle)."""
    start, minutes = spec["start"], spec.get("minutes")
    names_by_sign = {v.call_sign: v.name for v in cfg.fleet}
    result = []
    for v in spec["vehicles"]:
        moved = v["turnout"] is not None
        end = start + dt.timedelta(minutes=minutes - v["release"]) if minutes is not None and moved else None
        result.append({"name": names_by_sign[v["sign"]], "crew": v["crew"] if moved else 0,
                       "alerted": start + dt.timedelta(minutes=v["alert"]),
                       "departed": start + dt.timedelta(minutes=v["turnout"]) if moved else None,
                       "arrived": start + dt.timedelta(minutes=v["arrival"]) if v["arrival"] is not None else None,
                       "finished": end})
    return result


# ---------------------------------------------------------------- Übungsdienste
def seed_trainings(tenant, members, rng, today):
    P = today.year - 1
    slug, csa_count = tenant["slug"], 5 if tenant["slug"] == "musterstadt" else 2
    trainers = [m["name"] for m in members[:4]]
    place = f"Gerätehaus {tenant['name'].split()[-1]}"
    with db.connection(tenancy.tenant_path(slug)) as con:
        ids = {m["id"] for m in members}
        for m in members[:csa_count]:
            con.execute("UPDATE member SET csa = 1 WHERE id = ?", (m["id"],))
        top = max(m["weight"] for m in members)

        def attend(moment, boost=0.0, only=None):
            chosen = []
            for m in members:
                if (m.get("leaver") and moment >= m["leaver"]) or (m.get("joined") and moment < m["joined"]):
                    continue
                if only is not None and m["id"] not in only:
                    continue
                if rng.random() < min(0.97, 0.18 + 0.75 * m["weight"] / top + boost):
                    chosen.append(m["id"])
            return chosen

        def add(start, hours, topic, category, who, csa=False, notes=None, place_=None, word=None):
            trainings.create(con, {"topic": topic, "started_at": to_iso(start), "ended_at": to_iso(start + dt.timedelta(hours=hours)),
                                   "trainer": rng.choice(trainers), "place": place_ or place, "category": category,
                                   "notes": notes, "csa_load": csa, "checkin_word": word}, who)

        for year in (P, today.year):
            day, n = dt.date(year, 1, 8), 0
            while day <= dt.date(year, 12, 20):
                if day.weekday() != 0:
                    day += dt.timedelta(days=1)
                    continue
                if day < today and (day.month not in (7, 8) or n % 2 == 0):
                    topic, category = TRAINING_TOPICS[n % len(TRAINING_TOPICS)]
                    start = at(day, 19, 30)
                    add(start, 2, topic, category, attend(start), notes="Mit Nachbarwehr" if n % 9 == 4 else None)
                    n += 1
                day += dt.timedelta(days=14)
            for quarter in range(4):                              # Atemschutzübung je Quartal (Mittwoch)
                day = weekday_before(dt.date(year, quarter * 3 + 3, 25), 2)
                start = at(day, 18, 30)
                if start < at(today, 0):
                    agt = {m["id"] for m in members if m["agt_ok"]}
                    add(start, 3, "Atemschutzübung: Einsatz unter Atemschutz im Brandübungshaus", "Atemschutz",
                        attend(start, 0.2, agt), place_="Brandübungshaus Musterkreis")
        # CSA-Belastungsübung: Vorjahr alle, laufendes Jahr nur ein Teil (zeigt offene Pflicht)
        csa_ids = [m["id"] for m in members[:csa_count]]
        add(at(dt.date(P, 10, 14), 18, 0), 3, "CSA-Belastungsübung (Chemikalienschutzanzug)", "CSA", csa_ids, csa=True,
            place_="Brandübungshaus Musterkreis")
        if tenant["slug"] == "musterstadt":
            done = min(at(today, 0) - dt.timedelta(days=30), at(dt.date(today.year, 9, 20), 18, 0))
            add(done, 3, "CSA-Belastungsübung (Chemikalienschutzanzug)", "CSA", csa_ids[:3], csa=True,
                place_="Brandübungshaus Musterkreis")
        add(at(dt.date(P, 3, 7), 18, 0), 46, "Lehrgang Truppführer (Kreisfeuerwehrverband)", "Lehrgang",
            [m["id"] for m in members[3:6]], place_="Feuerwehrschule Musterland", notes="Mehrtägiger Lehrgang (Freitag bis Sonntag)")
        # Heute Abend bzw. in Kürze: Übung mit Anmeldewort und wartenden QR-Anmeldungen
        soon = at(today + dt.timedelta(days=3), 19, 30)
        add(soon, 2, "Gerätekunde Tanklöschfahrzeug und Wasserförderung", "Gerätekunde", [], word="Löschzug")
        upcoming = con.execute("SELECT id FROM training WHERE started_at = ?", (to_iso(soon),)).fetchone()["id"]
        for last, first in (("Dummy", "Uwe"), ("Neu", "Nora"), ("Neu", "Nils")):
            con.execute("INSERT OR IGNORE INTO training_checkin (training_id, last_name, first_name) VALUES (?,?,?)",
                        (upcoming, last, first))
        assert ids


# ---------------------------------------------------------------- Atemschutz
def seed_atemschutz(tenant, members, rng, today):
    """Persönliche Einträge (Einsatz, Übung, Strecke, extern), G26.3 und Abzeichnungen. Nur für die ersten zehn Personen
    (Atemschutzgeräteträger); das Demo-Konto ist die Person „Sample, Paul“ der Wehr Musterstadt."""
    slug = tenant["slug"]
    carriers = {m["id"]: m for m in members if m["agt_ok"]}
    ordered = [m for m in members if m["agt_ok"]]
    with db.connection(tenancy.tenant_path(slug)) as con:
        lead_name = ordered[0]["name"] if ordered else DEMO_MEMBER

        def entry(member, kind, start, minutes, place, keyword, source=None, external=0, organisation=None, notes=None,
                  reference=None, entered_by=None):
            start_bar = rng.choice((280, 290, 300))
            end_bar = max(40, int(start_bar - minutes * rng.uniform(3.2, 5.5)))
            device = None if external else rng.choice(atemschutz.DEVICES[:2])
            con.execute(
                "INSERT OR IGNORE INTO agt_entry (member_id, kind, started_at, ended_at, duration_min, place, keyword, start_bar, "
                "end_bar, external, organisation, notes, device, reference, responsible, entered_by, source_kind, source_id) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (member, kind, to_iso(start), to_iso(start + dt.timedelta(minutes=minutes)), minutes, place, keyword, start_bar,
                 end_bar, external, organisation, notes, device, reference, None if external else lead_name, entered_by,
                 source[0] if source else None, source[1] if source else None))

        def medical(member, examined, valid, with_file=True, confirmed=True):
            row = con.execute("INSERT INTO agt_medical (member_id, examined_on, valid_until, confirmed_by, confirmed_at) "
                              "VALUES (?,?,?,?,?)", (member, examined.isoformat(), valid.isoformat(),
                                                     DEMO_MEMBER if confirmed else None,
                                                     to_iso(at(examined + dt.timedelta(days=2), 9, 0)) if confirmed else None))
            if with_file:
                con.execute("INSERT INTO agt_medical_file (medical_id, member_id, filename, size, sha256, content) VALUES (?,?,?,?,?,?)",
                            (row.lastrowid, member, "G26-3-Bescheinigung.pdf", len(DEMO_PDF), hashlib.sha256(DEMO_PDF).hexdigest(), DEMO_PDF))

        for r in con.execute("SELECT a.member_id, a.agt_min, i.id, i.number, i.year, i.started_at, i.place, i.keyword, i.subcode FROM attendance a "
                             "JOIN incident i ON i.id = a.incident_id WHERE a.agt = 1 AND a.agt_min > 0").fetchall():
            if r["member_id"] in carriers and rng.random() < 0.9:
                start = dt.datetime.fromisoformat(r["started_at"]) + dt.timedelta(minutes=12)
                entry(r["member_id"], "einsatz", start, r["agt_min"], r["place"], f"{r['keyword']}.{r['subcode']}",
                      ("incident", r["id"]), notes="Innenangriff, Wärmebildkamera" if rng.random() < 0.1 else None,
                      reference=f"{r['number']}/{r['year']}" if r["number"] is not None else None)
        for r in con.execute("SELECT t.id, t.started_at, t.place, t.topic, a.member_id FROM training t "
                             "JOIN training_attendance a ON a.training_id = t.id WHERE t.category = 'Atemschutz'").fetchall():
            if r["member_id"] in carriers:
                entry(r["member_id"], "uebung", dt.datetime.fromisoformat(r["started_at"]) + dt.timedelta(minutes=20),
                      rng.randint(25, 45), r["place"], "Atemschutzübung", ("training", r["id"]))
        for m in ordered:
            for day in (dt.date(today.year - 1, 4, 12), dt.date(today.year - 1, 10, 20), today - dt.timedelta(days=95),
                        today - dt.timedelta(days=21)):
                if day < today and rng.random() < 0.75:
                    entry(m["id"], "strecke", at(day, 9, 30), rng.randint(18, 30), "Atemschutzstrecke Musterkreis", None,
                          external=1, organisation="Kreisfeuerwehrverband Musterland")
            # Übung unter Einsatzbedingungen (einmal im Jahr Pflicht): im Vorjahr fast alle, in diesem Jahr nur ein Teil
            for year, share in ((today.year - 1, 0.9), (today.year, 0.55)):
                day = dt.date(year, 9, 14) if year < today.year else today - dt.timedelta(days=50)
                if day < today and rng.random() < share:
                    entry(m["id"], "uebung_einsatz", at(day, 18, 30), rng.randint(30, 45), "Brandhaus Musterkreis",
                          "Heißausbildung")
            if rng.random() < 0.3:
                entry(m["id"], "einsatz", at(today - dt.timedelta(days=rng.randint(30, 200)), 15, 0), rng.randint(12, 33),
                      "Altwiesen", "B2.08", external=1, organisation="Feuerwehr Altwiesen (Nachbarhilfe)",
                      notes="Überörtliche Hilfe, Einsatz bei der Nachbarwehr")
        # G26.3: gültig, bald ablaufend (Erinnerungsfenster), abgelaufen, noch lange gültig, fehlend
        plan = (today + dt.timedelta(days=640), today + dt.timedelta(days=21), today - dt.timedelta(days=40),
                today + dt.timedelta(days=95), None)
        # Nachweise mit PDF der Bescheinigung; bestätigt von der Wehrführung – außer Nr. 3 (wartet) und Nr. 1 (Altbestand ohne PDF)
        for i, m in enumerate(ordered):
            until = plan[i] if i < len(plan) else today + dt.timedelta(days=rng.randint(200, 900))
            if until is None:
                continue
            exam = until - dt.timedelta(days=365 * 3)
            if i == 0:
                medical(m["id"], exam - dt.timedelta(days=1095), exam, with_file=True, confirmed=True)
            medical(m["id"], exam, until, with_file=i != 1, confirmed=i not in (1, 3))
        paul = con.execute("SELECT id FROM member WHERE name = ?", (DEMO_MEMBER,)).fetchone()
        if paul and slug == "musterstadt":
            # Formblatt: eine Übung unter Einsatzbedingungen für die Gruppe, erfasst und abgezeichnet von der Wehrführung
            day = today - dt.timedelta(days=30)
            for m in ordered[3:8]:
                if m["id"] != paul["id"]:
                    entry(m["id"], "uebung_einsatz", at(day, 19, 0), 40, "Übungscontainer Musterkreis", "Atemschutz-Gruppenübung",
                          entered_by=DEMO_MEMBER)
                    atemschutz.audit(con, DEMO_EMAIL, "agt.lead.entry.create", m["id"])
        if paul and slug == "musterstadt":
            con.execute("UPDATE member SET email = ? WHERE id = ?", (DEMO_EMAIL, paul["id"]))
            con.execute("INSERT OR REPLACE INTO agt_reminder (member_id, offsets) VALUES (?, '[60, 30, 14]')", (paul["id"],))
            # Wehrführung zeichnet ab (nicht die eigenen Einträge): rund die Hälfte, einzelne später geändert (veraltet)
            rows = con.execute("SELECT id, member_id, revision FROM agt_entry WHERE member_id != ? AND started_at < ? "
                               "AND started_at >= ? ORDER BY started_at", (paul["id"], to_iso(at(today - dt.timedelta(days=10), 0)),
                                                                           f"{today.year}-01-01")).fetchall()
            for r in rows:
                if rng.random() < 0.55:
                    con.execute("INSERT INTO agt_cosign (entry_id, member_id, revision, name, email) VALUES (?,?,?,?,?)",
                                (r["id"], r["member_id"], r["revision"], DEMO_MEMBER, DEMO_EMAIL))
                    atemschutz.audit(con, DEMO_EMAIL, "agt.cosign.sign", r["member_id"])
                    if rng.random() < 0.15:
                        con.execute("UPDATE agt_entry SET revision = revision + 1, notes = ?, modified = datetime('now', 'localtime') "
                                    "WHERE id = ?", ("Dauer nachträglich korrigiert", r["id"]))
            for m in ordered[1:3]:
                atemschutz.audit(con, DEMO_EMAIL, "agt.person.view", m["id"])


# ---------------------------------------------------------------- Ablauf
def seed_data(today=None):
    """Füllt die Demo-VG (siehe app.demo.seed) mit Einsätzen, Übungen und Atemschutz. True, wenn etwas angelegt wurde."""
    today = today or dt.date.today()
    tenancy.setup()
    with tenancy.central() as con:
        vg = con.execute("SELECT id FROM vg WHERE slug = ?", (VG_SLUG,)).fetchone()
        if not vg:
            raise RuntimeError("Demo-VG fehlt – erst app.demo.seed() ausführen.")
        vg_id = vg["id"]
        layer = tenancy.load_vg_layer(con, vg_id)
        rows = {r["slug"]: dict(r) for r in con.execute("SELECT id, slug, name FROM tenant WHERE vg_id = ?", (vg_id,))}
    tenants = {}
    for key, (slug, _name, station, _fleet, _people) in zip("mn", WEHREN):
        with db.connection(tenancy.tenant_path(slug)) as con:
            if con.execute("SELECT COUNT(*) FROM incident").fetchone()[0]:
                return False
            tenants[key] = {**rows[slug], "station": station, "config": tenancy.load_config(con, slug, layer)}
    rng = random.Random(SEED)
    writer = Writer(None, vg_id, tenants, rng, today)
    for tenant in tenants.values():
        writer.extend_members(tenant)
        tenant["members"] = writer.members(tenant)
    gen, P = writer.gen, today.year - 1
    fleets = {"m": ["01/46", "01/23", "01/34", "01/11", "01/19", "01/65", "01/91"],
              "n": ["02/45", "02/41", "02/53", "02/56", "02/18", "02/19"]}
    places = {"m": ["Musterstadt"] * 6 + ["Nebenhausen", "Autobahn A99", "Waldhausen"],
              "n": ["Nebenhausen"] * 6 + ["Musterstadt", "Hinterdorf"]}
    plans = {key: [] for key in tenants}
    shared = []                                   # (Schlüssel, Einsatz Musterstadt, Einsatz Nebenhausen, Besonderheit)

    # 1. Zufallseinsätze, einzelne davon wehrübergreifend
    share_ids = iter(range(1, 10_000))
    for year in (P, today.year):
        progress = 1.0 if year < today.year else ((today - dt.date(year, 1, 1)).days / 365 if (today - dt.date(year, 1, 1)).days > 7 else 0)
        for key, base in (("m", 125), ("n", 62)):
            for _ in range(round(base * progress)):
                spec = gen.incident(key, year, fleets[key], places[key])
                plans[key].append(spec)
                if key == "m" and domain.alarm_level(spec["keyword"]) in (2, 3) and spec["keyword"][0] in "BH" and rng.random() < 0.3:
                    other = {**spec, "vehicles": gen.vehicles(fleets["n"], rng.randint(1, 2), spec["start"], False),
                             "description": spec["description"]}
                    for flag in ("alarm_system", "building"):
                        other[flag] = spec.get(flag)
                    spec["shared_id"] = other["shared_id"] = f"{year}{next(share_ids):04d}"
                    plans["n"].append(other)
                    shared.append((spec["shared_id"], spec, other, None))
    # Unwettertage: viele kurze Einsätze in kurzer Zeit (Überschneidungen, Belastung)
    for year, day in ((P, dt.date(P, 7, 9)), (today.year, today - dt.timedelta(days=75))):
        for key, count in (("m", 11), ("n", 6)) if day.year == year else ():
            for _ in range(count):
                code, sub = rng.choice((("U2", "07"), ("U2", "06"), ("U2", "08"), ("U1", "04"), ("H1", "09"), ("U2", "03")))
                start = at(day, 15, 0) + dt.timedelta(minutes=rng.randint(0, 420))
                plans[key].append({
                    "start": start, "keyword": code, "subcode": sub, "place": rng.choice(places[key]), "minutes": rng.randint(25, 80),
                    "description": f"{KEYWORD_NAMES.get(f'{code}.{sub}', 'Unwetter')} / {rng.choice(STREETS)} {rng.randint(1, 40)}",
                    "vehicles": gen.vehicles(fleets[key], 1, start, False), "staff": 0})

    # 2. Testfälle
    for who, key, title, spec in cases(today):
        spec["filename"] = f"Testfall-{key}_{title.split(':')[0][:40].replace('/', '-')}.pdf"
        plans[who].append(spec)
    for i, (key, title, spec_m, spec_n, quirk) in enumerate(shared_cases(today), start=1):
        record = f"{today.year}{8000 + i}" if quirk != "dispatch_only" else None
        dispatch = f"{today.year}{9000 + i}"
        for who, spec in (("m", spec_m), ("n", spec_n)):
            if not spec:
                continue
            spec.update(dispatch_number=dispatch, bks_record_id=record, filename=f"Testfall-{key}_{title[:40]}.pdf")
            if spec.pop("people_n", None) == "none" and who == "n":
                spec["people"] = "none"
        if spec_n and quirk == "missing_n":
            spec_n["not_written"] = True
        if quirk == "keyword":
            spec_n["keyword"], spec_n["subcode"] = "H1", "09"
        plans["m"].append(spec_m) if spec_m else None
        plans["n"].append(spec_n)
        shared.append((key, spec_m, spec_n, quirk))

    # 3. IDs vergeben und schreiben
    counter = 0
    for plan in plans.values():
        for spec in plan:
            counter += 1
            spec.setdefault("dispatch_number", f"{spec['start'].year}{100000 + counter}")
            spec["bks_report_id"] = f"{7000000 + counter}"
            spec.setdefault("number", "auto")
    for key, tenant in tenants.items():
        with db.connection(tenancy.tenant_path(tenant["slug"])) as con:
            by_year = {}
            for spec in sorted((s for s in plans[key] if not s.get("not_written")), key=lambda s: s["start"]):
                by_year.setdefault(spec["start"].year, []).append(spec)
            for specs in by_year.values():
                number = 0
                for spec in specs:
                    if spec["number"] == "auto":
                        number += 1
                        spec["number"] = number
                    spec["id"] = writer.write(con, tenant, tenant["members"], spec, spec["number"])

    # 4. Zentrale: Stammdatensätze, Berichtsverzeichnis, Hinweise
    with tenancy.central() as con:
        for key, spec_m, spec_n, quirk in shared:
            if not any(s and s.get("bks_record_id") for s in (spec_m, spec_n)):
                continue
            record = (spec_m or spec_n)["bks_record_id"]
            vehicles = {}
            for who, spec in (("m", spec_m), ("n", spec_n)):
                if spec:
                    vehicles[who] = master_vehicles(spec, tenants[who]["config"])
            if quirk == "deviation":
                vehicles["m"][0]["arrived"] += dt.timedelta(minutes=3)
                vehicles["n"][0]["crew"] += 1
            first = spec_m or spec_n
            master = {"bks_record_id": record, "dispatch_number": first["dispatch_number"], "first_alarm": first["start"],
                      "keyword": "H2" if quirk == "keyword" else first["keyword"],
                      "subcode": "03" if quirk == "keyword" else first["subcode"],
                      "reported_as": KEYWORD_NAMES.get(f"{first['keyword']}.{first['subcode']}", ""), "town": first["place"],
                      "district": first["place"], "street": "Beispielstraße 8", "filename": f"Stammdatensatz-{key}.pdf",
                      "vehicles": [v for who in "mn" for v in vehicles.get(who, [])]}
            records.save_master(con, vg_id, master, DEMO_EMAIL)
            for who, spec in (("m", spec_m), ("n", spec_n)):
                if spec and not spec.get("not_written"):
                    records.register_report(con, tenants[who]["id"], {
                        "bks_report_id": spec["bks_report_id"], "bks_record_id": record, "unit": tenants[who]["config"].unit_marker,
                        "report_kind": "main" if who == "m" else "secondary", "number_text": f"{spec['number']}/{spec['start']:%y}"},
                        DEMO_EMAIL)
        missing = next(s for s in shared if s[3] == "missing_n")
        records.notify(con, tenants["n"]["id"], "missing",
                       f"Einsatz vom {records.format_date(missing[1]['start'])} (Zimmerbrand): 02/45, 02/41 laut Stammdatensatz "
                       "ausgerückt – noch kein eigener Bericht erfasst.", missing[1]["bks_record_id"], email=DEMO_EMAIL)
        deviation = next(s for s in shared if s[3] == "deviation")
        records.notify(con, tenants["n"]["id"], "deviation",
                       f"Einsatz {deviation[2]['number']}/{deviation[2]['start']:%Y} vom {records.format_date(deviation[2]['start'])}: "
                       "Bericht von Feuerwehr Musterstadt weicht ab – 02/45 Stärke: 6 ≠ 7", deviation[2]["bks_record_id"],
                       f"nebenhausen:{deviation[2]['id']}", deviation[2]["start"].year, DEMO_EMAIL)
        imported = next(s for s in shared if s[0] == "S01")
        records.notify(con, tenants["n"]["id"], "import",
                       f"Einsatz {imported[2]['number']}/{imported[2]['start']:%y} vom {records.format_date(imported[2]['start'])} "
                       "(Wohnungsbrand) von bki@demo.invalid eingelesen.", imported[2]["bks_record_id"],
                       f"nebenhausen:{imported[2]['id']}", imported[2]["start"].year, "bki@demo.invalid")
        records.review(con, vg_id, imported[1]["bks_record_id"], tenancy.vg_tenants(vg_id), DEMO_EMAIL)
    with db.connection(tenancy.tenant_path(tenants["n"]["slug"])) as con:        # weitergegebener Bericht liegt bereit
        missing = next(s for s in shared if s[3] == "missing_n")[2]
        store.add_pending(con, {"bks_report_id": f"{7900000}", "bks_record_id": missing["bks_record_id"],
                                "number_text": "17/26", "first_alarm": missing["start"], "keyword": "B2", "subcode": "05",
                                "reported_as": "Nebengebäude"}, "Nebenbericht-Demo.pdf", MINIMAL_PDF, "bki@demo.invalid")

    # 5. Übungsdienste, Atemschutz, Zuordnung des Demo-Kontos, Ausgeschiedene
    for key, tenant in tenants.items():
        seed_trainings(tenant, tenant["members"], random.Random(f"t-{key}"), today)
        seed_atemschutz(tenant, tenant["members"], random.Random(f"a-{key}"), today)
        with db.connection(tenancy.tenant_path(tenant["slug"])) as con:
            for m in tenant["members"]:
                if m.get("leaver"):
                    con.execute("UPDATE member SET active = 0 WHERE id = ?", (m["id"],))
    with tenancy.central() as con:
        tenancy.grant(con, DEMO_EMAIL, "lead", tenants["m"]["id"])      # Wehrführung: Atemschutz-Auswertung und Abzeichnen
    return True
