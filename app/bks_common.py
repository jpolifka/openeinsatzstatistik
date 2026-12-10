"""Formatunabhängige BKS-Kennungen, Stichworte und Funkrufnamen."""
import functools
import re

KINDS = {"Stammdatensatz": "master", "Hauptbericht": "main", "Nebenbericht": "secondary"}
# Ortsteil/Kennung höchstens 30 Zeichen: ohne Grenze wächst der Aufwand auf langen Zeilen quadratisch
PERSON_VEHICLE = re.compile(r"(?:[A-Z]{2} )?[A-Z][A-Z0-9#.ÄÖÜ]{0,29} \d\d/\d\d-\d\d")
# Kreiskennung der Einheit nach OPTA: amtliches Kfz-Unterscheidungszeichen (NR, MYK, DÜW …); führen Stadt- und
# Landkreis dasselbe Zeichen, trägt der Landkreis ein nachgestelltes „#“ (NR#, KL#)
COUNTY = r"[A-ZÄÖÜ]{1,3}#?"
UNIT_ID = re.compile(r"^(" + COUNTY + r")\.[A-ZÄÖÜ0-9]{1,10}$")
SHORT_CALL_SIGN = re.compile(r"(\d\d/\d\d)-\d\d$")

@functools.lru_cache(maxsize=32)
def _call_sign_pattern(unit_prefix):
    """Funkrufname eines Fahrzeugs der Einheit, z. B. "FL NR#.ABC 02/45-01" -> 02/45."""
    return re.compile("^" + re.escape(unit_prefix) + r"(\d\d/\d\d)-\d\d")



def _parse_keyword(text, report):
    # Auch „D01.02“ (führende Null der Stufe) ist „D1“ / „02“; Zahlen mit einer Ziffer werden auf zwei aufgefüllt
    m = re.match(r"\s*([A-Za-z])0*(\d)\.(\d{1,2})(?!\d)", text)
    if m:
        return m.group(1).upper() + m.group(2), m.group(3).zfill(2)
    if "sicherheitswache" in text.lower():
        return "S1", "00"
    report["warnings"].append(f"Stichwort '{text}' nicht erkannt")
    return text, ""


def parse_number(text):
    """Laufende Nr. aus der Einsatzbericht-Nr. "34/26", auch mit Kürzel davor wie "B67/2026" oder "FEZ 36/2026"."""
    m = re.match(r"[A-Za-zÄÖÜäöü]*\s*(\d+)\s*/\s*(\d+)", text)
    return int(m.group(1)) if m else None


def clean_alarm_system(text):
    """Nummer der Gefahrenmeldeanlage; „0“ und „-“ heißen: keine angegeben."""
    text = (text or "").strip()
    return None if text in ("", "0", "-") else text


TACTICS = ("Innenangriff", "Außenangriff")


def clean_tactic(text):
    """Einsatztaktik wie im Bericht („Innenangriff“, „Außenangriff“); anderes bleibt unverändert, leer -> None."""
    text = (text or "").strip()
    return next((t for t in TACTICS if t.lower() == text.lower()), text) or None
