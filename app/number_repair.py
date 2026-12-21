# -*- coding: utf-8 -*-
"""Einmalige Korrektur gespeicherter Einsatz-Nr. beim Start.

Früher vergab die App selbst Nummern: die „nächste freie“, wenn die Nr. eines Berichts fehlte oder belegt war
(ein einziger Lesefehler verschob so alle folgenden), und bei der Einstellung „nach Datum durchnummerieren“
alle. Hier bekommen diese Einsätze wieder die Nr. aus ihrem Bericht; ist keine erkennbar oder ist sie belegt,
bleibt die Nr. leer (Anzeige „xx/Jahr“). Von Hand geänderte Nummern bleiben.

Woran man die betroffenen Einsätze erkennt (früherer Hinweistext bzw. die Einstellung „numbering“), wird dabei
entfernt – ein zweiter Lauf ändert deshalb nichts.
"""
import json
import logging
import re

from app import db, report, tenancy

log = logging.getLogger(__name__)

INVENTED = "nächste freie Nr."            # Teil beider früherer Hinweise beim Übernehmen
_TAKEN = re.compile(r"Einsatzbericht-Nr\. (\d+)/\d\d ist schon")
_FROM_REPORT = ("pdf", "bks_xlsx")


def repair():
    with tenancy.central() as con:
        by_date_vgs = {r[0] for r in con.execute(
            "SELECT vg_id FROM vg_setting WHERE key = 'numbering' AND value = ?", (json.dumps("by_date"),))}
        tenants = con.execute("SELECT slug, vg_id FROM tenant WHERE slug NOT IN "
                              "(SELECT slug FROM tenant_archive)").fetchall()
    for t in tenants:
        _repair_tenant(t["slug"], t["vg_id"] in by_date_vgs)
    # Erst wenn alle Wehren korrigiert sind: Die Einstellung sagt, wo noch zu korrigieren ist
    with tenancy.central() as con:
        con.execute("DELETE FROM vg_setting WHERE key = 'numbering'")
    for t in tenants:
        with db.connection(tenancy.tenant_path(t["slug"])) as con:
            con.execute("DELETE FROM setting WHERE key = 'numbering'")


def _reported_number(row, warnings):
    """Nr., die im Bericht des Einsatzes steht: aus dem früheren Hinweis, dem Verzeichnis der eingelesenen
    Berichte (Nummerntext) oder dem Dateinamen."""
    for warning in warnings:
        if match := _TAKEN.search(warning):
            return int(match.group(1))
    number_text = None
    if row["bks_report_id"]:
        with tenancy.central() as con:
            found = con.execute("SELECT number_text FROM record_report WHERE bks_report_id = ?",
                                (row["bks_report_id"],)).fetchone()
        number_text = found["number_text"] if found else None
    number = report.number_from_text(number_text)
    return report.number_from_filename(row["filename"]) if number is None else number


def _repair_tenant(slug, vg_by_date):
    with db.connection(tenancy.tenant_path(slug)) as con:
        own = con.execute("SELECT value FROM setting WHERE key = 'numbering'").fetchone()
        by_date = json.loads(own["value"]) == "by_date" if own else vg_by_date
        candidates, occupied = [], set()
        for row in con.execute("SELECT id, year, number, source, filename, bks_report_id, warnings, manual_fields "
                               "FROM incident ORDER BY id").fetchall():
            warnings = json.loads(row["warnings"] or "[]")
            affected = by_date or any(INVENTED in w for w in warnings)
            if affected and "number" not in json.loads(row["manual_fields"] or "[]"):
                candidates.append((row, warnings))
            elif row["number"] is not None:
                occupied.add((row["year"], row["number"]))
        if not candidates:
            return
        con.executemany("UPDATE incident SET number = NULL WHERE id = ?", [(row["id"],) for row, _ in candidates])
        # Nummern aus Berichten zuerst; Einsätze ohne Bericht (Altdaten) behalten ihre nur, wenn sie frei bleibt
        candidates.sort(key=lambda c: c[0]["source"] not in _FROM_REPORT)
        changed = 0
        for row, warnings in candidates:
            from_report = row["source"] in _FROM_REPORT
            wanted = _reported_number(row, warnings) if from_report else row["number"]
            number = None if (row["year"], wanted) in occupied else wanted
            kept = [w for w in warnings if INVENTED not in w]
            if number is not None:
                occupied.add((row["year"], number))
            elif from_report:
                note = report.number_taken_warning(wanted, row["year"]) if wanted is not None and row["year"] \
                    else "Einsatzbericht-Nr. nicht erkannt"
                if note not in kept:
                    kept.append(note)
            different = number != row["number"] or kept != warnings
            changed += number != row["number"]
            con.execute("UPDATE incident SET number = ?, warnings = ?, revision = revision + ? WHERE id = ?",
                        (number, json.dumps(kept, ensure_ascii=False), int(different), row["id"]))
    if changed:
        log.info("Einsatz-Nr. in %s korrigiert: %d Einsätze", slug, changed)
