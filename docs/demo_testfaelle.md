# Demo: Testfälle

Die öffentliche Demo (`docker-compose.demo-online.yml`, Daten aus `app/demo_data.py`) enthält zu jeder Auswertung und jedem Sonderfall
mindestens einen erfundenen Einsatz. Jeder Testfall trägt im Dateinamen des Einsatzes die Kennung, z. B. `Testfall-T07_…`
(Einsatzdetail → Berichtsdatei); wehrübergreifende Fälle haben die Kennung `S…` und liegen in beiden Wehren bzw. im Prüfprotokoll.
Die Zeitpunkte der Fälle im laufenden Jahr hängen vom Starttag der Demo ab (`recent`), die im Vorjahr sind fest.

Zusätzlich gibt es rund 400 Zufallseinsätze in zwei Jahren (Wehr Musterstadt und Nebenhausen), zwei Unwettertage, Übungsdienste
(inkl. CSA-Belastungsübung, Lehrgang und einer Übung mit Anmeldewort „Löschzug“ und wartenden QR-Anmeldungen), persönliche
Atemschutz-Einträge (Einsatz, Übung unter Einsatzbedingungen mit offenen Pflichtübungen, Übung, Strecke) samt Atemschutzpass, ein
Formblatt-Eintrag der Wehrführung (`erfasst von`), G26.3 mit PDF (bestätigt, wartend, Altbestand ohne PDF), Erinnerung und
Abzeichnungen (Demo-Konto = Person „Sample, Paul“, Rolle Wehrführung in Musterstadt),
Stammdatensätze, Prüfprotokoll mit Befunden, Hinweise und einen weitergegebenen Bericht.

| Kennung | Was der Einsatz zeigt |
|---|---|
| T01 | Bedarfsplan werktags tagsüber pünktlich |
| T02 | Bedarfsplan werktags nachts pünktlich |
| T03 | Bedarfsplan Wochenende tagsüber |
| T04 | Bedarfsplan Wochenende nachts |
| T05 | Feiertag (1. Weihnachtstag) |
| T06 | Zu spät: Eintreffen nach der Zeitgrenze |
| T07 | Zweite Zeitgrenze: Kräfte nach 10 und 15 Minuten |
| T08 | Einsatzbeginn kurz vor Mitternacht (Minuten über 24 Uhr) |
| T09 | Ohne Eintreffzeit (nicht in der Bedarfsplan-Quote) |
| T10 | Abbruch vor dem Eintreffen gilt als rechtzeitig |
| T11 | Alarmstufe 1 zählt nicht zum Bedarfsplan |
| T12 | Alarmstufe 2 außerhalb des Plan-Orts (Ort Nebenhausen) |
| T13 | Einsatzort „sonstige“ (Autobahn) |
| T14 | Lange Ausrückdauer nachts |
| T15 | Kräfteaufbau nach 5, 10 und 15 Minuten |
| T16 | Langer Großbrand (über sechs Stunden, fünf Fahrzeuge) |
| T17 | Einsatz über Mitternacht hinaus |
| T18 | Gleichzeitige Einsätze (Überschneidung), Teil 1 |
| T19 | Gleichzeitige Einsätze (Überschneidung), Teil 2 |
| T20 | Dauer über 24 Stunden (Plausibilitätshinweis) |
| T21 | Ohne Einsatzende |
| T22 | Ohne Anwesenheitsliste |
| T23 | Ohne Einheitsführung |
| T24 | Fahrzeug ohne Zeiten und Stärke |
| T25 | Ohne Einsatznummer (Anzeige „xx/Jahr“, Hinweis über der Einsatzliste) |
| T26 | Altdaten ohne Berichtsdetails (Atemschutz, Einsatz, Bereitschaft unbekannt) |
| T27 | Abbruch: technischer Defekt der Anlage (Normangabe) |
| T28 | Abbruch: Täuschungsalarm |
| T29 | Abbruch: kein Schadenereignis |
| T30 | Abbruch: Einsatz nicht erforderlich |
| T31 | Abbruch: in Bereitstellung |
| T32 | Abbruch: sonstiger Grund |
| T33 | Abbruch: Normangabe abgeschnitten (gleicher Grund wie T27) |
| T34 | Brandmeldeanlage Nr. 4711, Pflegeheim Sonnenhof |
| T35 | Brandmeldeanlage Nr. 4711, Pflegeheim Sonnenhof |
| T36 | Brandmeldeanlage Nr. 4711, Pflegeheim Sonnenhof |
| T37 | Brandmeldeanlage Nr. 0815, Grundschule Am Park |
| T38 | Brandmeldeanlage Nr. 0815, Grundschule Am Park |
| T39 | Brandmeldeanlage ohne Nummer, Gewerbehalle Nord |
| T40 | Brandmeldeanlage ohne Nummer, Gewerbehalle Nord |
| T41 | Brandmeldeanlage ohne Nummer, ohne Objekt |
| T42 | Echter Brand an einer Brandmeldeanlage (B2.01 mit Anlagennummer) |
| T43 | Fahrzeug nur zur Bereitstellung (nicht abgerechnet) |
| T44 | Fahrzeug alarmiert, aber nicht ausgerückt |
| T45 | Fahrzeug über Mitternacht im Einsatz |
| T46 | Atemschutz: drei Träger, lange Einsatzzeit unter Atemschutz |
| T47 | Atemschutz: ausdrücklich keiner eingesetzt |
| T48 | Brand: Innenangriff, schnell unter Kontrolle |
| T49 | Brand: Außenangriff mit Brandwache |
| T50 | Brand ohne Zeitangaben („Brand unter Kontrolle“ fehlt) |
| T51 | Brandnachschau (zählt nicht zum Brandverlauf) |
| T52 | Brandsicherheitswache |
| T53 | Menschenrettung: gerettete und verletzte Personen |
| T54 | Tierrettung |
| T55 | Schwerer Unfall mit Toten und verletzter Einsatzkraft |
| T56 | Leichenbergung |
| T57 | Verletzte ausdrücklich null (nicht „nicht angegeben“) |
| T58 | Nachteinsatz am Wochenende |
| T59 | Von Hand erfasst und nachbearbeitet |
| T60 | Mehrere Hinweise aus dem Einlesen |
| T61 | Nebenhausen: Bedarfsplan im eigenen Ort pünktlich |
| T62 | Nebenhausen: zu spät (Fahrzeug ohne Besatzung nachts) |
| T63 | Nebenhausen: Gerätewagen Atemschutz und Messtechnik |
| T64 | Nebenhausen: Absicherung / Unterstützung (Stufe 1) |
| S01 | Wehrübergreifend, beide Berichte stimmen überein |
| S02 | Wehrübergreifend, Bericht der Nebenhausener Wehr fehlt (Prüfprotokoll; in Nebenhausen eine Lücke in den Einsatz-Nr.) |
| S03 | Wehrübergreifend, Stärke und Zeit weichen vom Stammdatensatz ab |
| S04 | Wehrübergreifend, Stichwort im Bericht weicht vom Stammdatensatz ab |
| S05 | Wehrübergreifend, Bericht einer Wehr noch ohne Anwesenheit |
| S06 | Wehrübergreifender Fehlalarm (Kostenersatz mit Pauschale) |
| S07 | Wehrübergreifende Brandsicherheitswache (Kostenersatz) |
| S08 | Wehrübergreifender Großbrand mit überörtlicher Hilfe |
| S09 | Nur Leitstellennummer gemeinsam (Altdaten ohne BKS-Stammdatensatz) |
