"use strict";

// Neuigkeiten für die Benutzer (Reiter „Neuigkeiten“ im Hilfefenster). Neueste Version oben.
// Texte für Anwender: was sich in der Bedienung ändert, keine Technik. HTML erlaubt.
// Ein neuer Eintrag mit neuem Datum markiert das ?-Symbol im Kopf, bis die Neuigkeiten gelesen sind. Kommt am selben Tag
// noch ein Eintrag hinzu, bekommt er `version` ("JJJJ-MM-TT.2", dann .3 …); ohne `version` gilt das Datum.
const CHANGELOG = [
  {
    date: "2026-12-21",
    items: [
      "<b>Einsatznummern kommen nur noch aus dem Bericht:</b> Wird keine erkannt oder ist sie schon vergeben, bleibt sie leer und erscheint als „xx/26“ (xx/Jahr). Vorher vergab die App die „nächste freie“, wodurch ein einziger Lesefehler alle folgenden Nummern verschieben konnte. Die Einstellung „nach Datum durchnummerieren“ gibt es nicht mehr.",
      "<b>Bestehende Einsätze wurden korrigiert:</b> Von der App vergebene Nummern sind wieder durch die Nummer aus dem Bericht ersetzt, soweit erkennbar. Von Hand geänderte Nummern sind geblieben. Bitte prüfen Sie die Liste. Selbst eingetragene Angaben im persönlichen Atemschutz-Nachweis behalten die alte Nummer.",
      "<b>Lücken auf einen Blick:</b> Über der Einsatzliste stehen die im Jahr fehlenden Nummern und wie viele Einsätze noch keine haben. Das BKS-Portal zählt Haupt- und Nebenberichte getrennt, deshalb kann eine Lücke auch echt sein.",
    ],
  },
  {
    date: "2026-12-16",
    items: [
      "<b>Frischere Bedienung:</b> Beim Wechsel von Reitern und Auswahlleisten (z. B. Einsatzart) gleitet die Markierung zum gewählten Eintrag. Ein/Aus-Einstellungen sind jetzt Schalter statt Kästchen. Das Suchfeld hat eine Lupe und wird beim Hineinklicken breiter. Wer im System „Bewegung reduzieren“ eingestellt hat, sieht alles ohne Animation.",
    ],
  },
  {
    date: "2026-12-15",
    items: [
      "<b>G26.3-Nachweis für andere:</b> Wer als Wehrführung einen Nachweis samt PDF für eine Person einträgt, bekommt die Datei jetzt auch dann übernommen, wenn er selbst Atemschutz-Geräteträger ist. Vorher kam fälschlich „Bitte die Bescheinigung als PDF anhängen“.",
    ],
  },
  {
    date: "2026-12-13",
    version: "2026-12-13.4",
    items: [
      "<b>Serverordner einlesen (nur Superadmin):</b> Sehr viele Berichte lassen sich einlesen, ohne sie hochzuladen: Der Betreiber legt sie im Ordner „import“ des Datenordners ab, in der Gesamtansicht einer Verbandsgemeinde erscheint im Import-Fenster der Knopf „Serverordner einlesen“. Für alle anderen gelten die bisherigen Grenzen beim Hochladen.",
    ],
  },
  {
    date: "2026-12-13",
    version: "2026-12-13.4",
    items: [
      "<b>Gleiche Einsatzbericht-Nr. bei verschiedenen Einsätzen:</b> Das BKS-Portal zählt Haupt- und Nebenberichte getrennt, deshalb kann dieselbe Nr. zwei verschiedene Einsätze meinen. Ein Bericht wird nicht mehr für einen anderen Einsatz mit gleicher Nr. gehalten (und dadurch nicht mehr zum Überschreiben vorgeschlagen); beim Übernehmen bekommt er die nächste freie Nr., mit Hinweis im Einsatz.",
    ],
  },
  {
    date: "2026-12-13",
    version: "2026-12-13.3",
    items: [
      "<b>Mehrere Fassungen eines Berichts im Stapel:</b> Enthält ein Stapel zum selben Einsatz mehrere Berichte derselben Einheit (im Portal neu angelegt oder korrigiert), gilt die neueste Fassung; ältere mit denselben Fahrzeugen werden übersprungen und unter „Hinweise“ genannt. Weichen die Fahrzeuge ab, bleiben beide stehen und tragen einen Prüfhinweis.",
    ],
  },
  {
    date: "2026-12-13",
    version: "2026-12-13.2",
    items: [
      "<b>Viele Berichte nacheinander übernehmen:</b> Bei der Nummerierung nach Datum verschieben sich beim Übernehmen die Nummern anderer Einsätze. Die übrigen Berichte im Einlesefenster meldeten danach fälschlich „Der Einsatz wurde inzwischen geändert“. Das Fenster gleicht sich jetzt selbst ab.",
    ],
  },
  {
    date: "2026-12-13",
    items: [
      "<b>Erneutes Einlesen:</b> Enthält der Bericht keine Anwesenheitsliste, ist das beim Aktualisieren eines erfassten Einsatzes kein Prüfhinweis mehr – die erfasste Anwesenheit bleibt, wie sie ist (auch wenn dort noch keine erfasst ist).",
    ],
  },
  {
    date: "2026-12-10",
    items: [
      "<b>Einlesen:</b> Fahrzeuge, die im Bericht von Hand erfasst wurden (nur „01/11-01“, klein geschrieben oder ohne „#“), werden jetzt als eigene Fahrzeuge erkannt. Damit kommen Einsatzbeginn, -ende und Ausrückzeiten auch aus diesen Berichten.",
      "<b>Einlesen:</b> Fehlt die Alarmzeit der Fahrzeuge, liegt der Einsatzbeginn nie nach dem ersten Ausrücken. Liegt das Ende trotzdem vor dem Beginn (Datumsfehler im Bericht), bleibt das Ende leer und der Bericht lässt sich übernehmen; das Ende wird dann von Hand eingetragen.",
      "<b>Einlesen:</b> Stichworte wie „D 01.02“ (mit Leerzeichen) und Grundstufen wie „B1“, „H1“ oder „W1“ werden erkannt.",
      "<b>Einlesen:</b> Steht dieselbe Person mehrfach in der Anwesenheitsliste (zwei Funktionen), wird sie einmal mit allen Funktionen übernommen; ein Hinweis zeigt das an.",
      "<b>Erneutes Einlesen:</b> Frei formulierte Stichworte (Groß-/Kleinschreibung) und die Beschreibung (führendes Leerzeichen) werden nicht mehr als Abweichung gemeldet.",
    ],
  },
  {
    date: "2026-12-09",
    items: [
      "<b>Einlesen:</b> Stichworte mit führender Null wie „D01.02“ werden als D1 / Stufe 02 erkannt.",
      "<b>Einlesen bei Nummerierung nach Datum:</b> Die Nr. aus dem Bericht gilt beim erneuten Einlesen nicht mehr als Abweichung, und ein bereits erfasster Einsatz wird mit seiner von der App vergebenen Nr. angezeigt.",
      "<b>Einlesen:</b> Ist derselbe Bericht (gleiche BKS-Berichts-ID) mehrfach im Stapel, wird er nur einmal übernommen; die weiteren Dateien meldet die App als übersprungen. FEZ-Berichte werden als solche benannt.",
      "<b>Einlesen:</b> Steht im Bericht kein Einheitsführer, wird der Einsatzleiter ohne Prüfhinweis als Einheitsführung eingetragen – auch wenn er in der Anwesenheit fehlt. Der Hinweis erscheint nur noch, wenn der Bericht keinen von beiden nennt.",
      "<b>Hinweise:</b> Über dem Hinweisfeld schließt <b>Alle erledigen</b> alle offenen Hinweise auf einmal – praktisch nach einem großen Import. Bereitliegende Berichte zur Übernahme bleiben erhalten.",
    ],
  },
  {
    date: "2026-12-04",
    items: [
      "<b>Atemschutzpass:</b> Unter Atemschutz → Meine Einträge öffnet der Knopf <b>Atemschutzpass</b> deine Dokumentation in den Tabellen des gedruckten Passes (G 26.3, Übungsstrecke, Einsätze und Übungen unter einsatzmäßigen Bedingungen) – druckbar als A4 quer. Die Einträge haben dafür neue Angaben: Einsatznummer und Geräteart; die Drücke sind weiter optional.",
      "<b>Übung unter Einsatzbedingungen:</b> Neue Art für Übungen im Brandhaus, Übungscontainer oder bei der Heißausbildung. Sie wird wie der Streckendurchgang einmal im Jahr verlangt: Du siehst in deiner Ansicht, ob beides für das Jahr eingetragen ist, und die Wehrführung sieht in der Auswertung, bei wem es noch „fehlt“ (auch als Liste „nur Personen mit offener Pflichtübung“).",
      "<b>Formblatt für Atemschutzübungen:</b> Wehrführung und Stellvertretung finden unter Atemschutz → Formblatt eine Übung, die sie einmal erfassen und für alle Teilnehmenden ankreuzen – jede Person bekommt den Eintrag in ihre Dokumentation (optional gleich abgezeichnet).",
      "<b>Erfassen für andere:</b> In der Auswertung können Wehrführung und Stellvertretung Einträge und G26.3-Nachweise auch für Personen erfassen, ändern oder löschen, die z. B. kein Handy dabei hatten oder keine E-Mail im Personalstamm haben. Das steht am Eintrag („erfasst von …“) und im Protokoll; Notizen bleiben bei der Person.",
      "<b>G26.3 nur mit Bescheinigung:</b> Ein Nachweis braucht jetzt das PDF der ärztlichen Bescheinigung. Die Wehrführung prüft es und bestätigt den Nachweis; bis dahin steht „wartet auf Bestätigung“. Ältere Nachweise ohne PDF sind markiert. Hinweis für die Verbandsgemeinde: Die neuen Daten beschreibt die AVV-Vorlage Version 7.",
    ],
  },
  {
    date: "2026-12-02",
    version: "2026-12-02.2",
    items: [
      "<b>Kennzahlen der Übungen:</b> Unter Personal → Übungen stehen jetzt wie bei den Einsätzen vier Kacheln: Übungen je Woche, durchschnittliche Übungsdauer, Übungsstunden und Personalstunden (Dauer × Teilnehmer).",
    ],
  },
  {
    date: "2026-12-02",
    items: [
      "<b>Mehrere Einsätze auf einmal löschen:</b> Wehrführung und Wehrleitung (samt Stellvertretung) finden über der Einsatzliste den Knopf <b>Auswählen</b>. Damit lassen sich mehrere Einsätze ankreuzen und gemeinsam löschen – oder mit „Alle Einsätze löschen …“ alle Einsätze eines Jahres bzw. aller Jahre. Zur Sicherheit wird dafür der Name der Wehr abgefragt; ein Rückgängig gibt es hier nicht.",
    ],
  },
  {
    date: "2026-11-29",
    items: [
      "<b>Anmeldewort statt PIN:</b> Bei der Anmeldung zum Übungsdienst per QR-Code gibt es keine Zahlen-PIN mehr. Beim Erfassen einer Übung legst du selbst ein Wort fest (z. B. „Löschzug“), das du vor Ort ansagst. Es ist schon mit dem Wort der letzten Übung vorbelegt.",
    ],
  },
  {
    date: "2026-11-27",
    version: "2026-11-27.10",
    items: [
      "<b>Einsätze auch aus „Zeiten & Kräfte“ und „Belastung“:</b> Ein Klick auf die Zahl der Einsätze (Zeitfenster, Ort, lange, nächtliche und Wochenend-Einsätze, Dauerklassen) öffnet die passende Einsatzliste.",
      "<b>Kacheln oben anklickbar:</b> Die vier Kacheln in allen Auswertungen führen jetzt zu den passenden Einsätzen (z. B. Abbrüche, Fehlalarme, Atemschutz, Brandeinsätze, Verletzte).",
    ],
  },
  {
    date: "2026-11-27",
    version: "2026-11-27.9",
    items: [
      "<b>Zwei FEZ:</b> In den Einstellungen (BKS-Kennung) lassen sich jetzt zwei FEZ eintragen (FEZ 1 und FEZ 2, z. B. für Tag und Nacht). Beide werden im Bericht erkannt und zählen für das Einsatzende. Nutzen mehrere Verbandsgemeinden dieselbe FEZ, trägt jede VG dieselbe Kennung ein.",
      "<b>Einsätze direkt aus der Auswertung:</b> In „Abbrüche & Anlagen“, „Fahrzeuge & Atemschutz“ und „Brand & Rettung“ führen Zahlen und Balken (Abbruchgrund, Anlage/Objekt, Fahrzeug, Atemschutz, Brandeinsätze, Personenschäden) in die passend gefilterte Einsatzliste.",
    ],
  },
  {
    date: "2026-11-27",
    version: "2026-11-27.8",
    items: [
      "<b>Willkommensmail für Führungspersonen:</b> Wer als Wehrführung, Wehrleitung, Stellvertretung, Inspekteur oder Leitstellenleitung angelegt wird, bekommt einmal eine Mail mit Anmeldung und den ersten Schritten – im Aussehen der Wehr.",
    ],
  },
  {
    date: "2026-11-27",
    version: "2026-11-27.7",
    items: [
      "<b>Atemschutz nachhalten:</b> Wehrführung und Stellvertretung sehen unter Atemschutz → Auswertung per Klick auf den Namen alle Einträge einer Person (Einsätze, Übungen, Strecken mit Dauer, Ort, Druck und Abzeichnung) und ihre G26.3-Nachweise – ohne Notizen – und können das als PDF drucken. Jeder Abruf wird protokolliert. Der Auftragsverarbeitungsvertrag hat dazu eine neue Fassung.",
    ],
  },
  {
    date: "2026-11-27",
    version: "2026-11-27.6",
    items: [
      "<b>Atemschutz-Nachweis drucken:</b> Unter Atemschutz → Meine Einträge gibt es „Als PDF drucken“. Der Ausdruck enthält alle Einsätze, Übungen und Streckendurchgänge des Jahres samt Abzeichnung sowie die G26.3-Nachweise. Im Druckfenster „Als PDF speichern“ wählen.",
      "<b>Atemschutz-Auswertung drucken:</b> Auch die Auswertung der Wehrführung lässt sich als PDF drucken (Summen je Person und G26.3-Ablauf, weiterhin ohne Einzeleinträge).",
    ],
  },
  {
    date: "2026-11-27",
    version: "2026-11-27.5",
    items: [
      "<b>Atemschutz abzeichnen:</b> Wehrführung und Stellvertretung zeichnen einzelne Atemschutz-Einträge unter Atemschutz → Abzeichnen mit ihrem Namen ab (ohne Notizen). Die Person sieht in ihrer Liste, wer abgezeichnet hat; nach einer Änderung gilt die Abzeichnung als veraltet. Das Signieren von Einsätzen und Übungen entfällt. Der Auftragsverarbeitungsvertrag hat dazu eine neue Fassung.",
      "<b>CSA-Belastungsübung:</b> Unter Einstellungen → Personen lässt sich „CSA-Träger/in“ ankreuzen (mit Protokoll). Übungen können als CSA-Belastungsübung gekennzeichnet werden; unter Personal → Übungen sieht man, wer sie im Jahr schon absolviert hat.",
      "<b>Zugangsmail:</b> Beim Eintragen einer E-Mail im Personenstamm lässt sich ankreuzen, dass die Person per Mail über ihren Zugang informiert wird.",
      "<b>Atemschutz:</b> Auch die Stellvertretung der Wehrführung sieht die Atemschutz-Auswertung (Summen, G26.3-Ablauf).",
    ],
  },
  {
    date: "2026-11-27",
    version: "2026-11-27.4",
    items: [
      "<b>Einsicht durch die Administration:</b> Superadmins können die Atemschutz-Einträge einer Person für Support und Prüfung nur lesend einsehen. Jede Einsicht wird protokolliert und der Person in ihrer Atemschutz-Ansicht unter „Einsicht durch die Administration“ angezeigt.",
    ],
  },
  {
    date: "2026-11-27",
    version: "2026-11-27.3",
    items: [
      "<b>Atemschutz-Prüfung für Superadmins:</b> Unter Einstellungen → Atemschutz-Prüfung stehen je Wehr nur Zahlen (Personen, E-Mails, Zugänge, Einträge), der Abgleich der Rechte und die letzten Zugriffe der Wehrführung. Inhalte und Daten einzelner Personen zeigt sie nie.",
    ],
  },
  {
    date: "2026-11-27",
    version: "2026-11-27.2",
    items: [
      "<b>Wehrwechsel mit Atemschutz-Dokumentation:</b> Wechselt eine Person in eine andere Wehr der Verbandsgemeinde, nimmt sie ihre E-Mail und ihre Atemschutz-Einträge mit – anonymisiert (ohne Verweise auf Einsätze und Übungen der bisherigen Wehr, ohne Stichwort und Notizen). In der bisherigen Wehr wird alles gelöscht.",
    ],
  },
  {
    date: "2026-11-27",
    items: [
      "<b>Atemschutz-Dokumentation:</b> Neuer Reiter „Atemschutz“. Jede Person führt dort ihre eigenen Einsätze, Übungen und Streckendurchgänge (Ort, Dauer, Start- und Enddruck) sowie den G26.3-Nachweis – auch Einträge aus einer Werk- oder Berufsfeuerwehr. Einsätze und Übungen lassen sich aus der Einsatzstatistik übernehmen. Auf Wunsch erinnert eine E-Mail 2 Monate, 1 Monat und 2 Wochen vor Ablauf der G26.3.",
      "<b>Zugang über die E-Mail im Personenstamm:</b> Die Wehrführung trägt die E-Mail-Adresse unter Einstellungen → Personen ein; damit sieht die Person nach der Anmeldung nur ihre eigene Atemschutz-Ansicht. Andere Personen sind nie einsehbar. Die Wehrführung sieht unter Atemschutz → Auswertung nur Summen je Person und den Ablauf der G26.3.",
    ],
  },
  {
    date: "2026-11-23",
    items: [
      "<b>QR-Anmeldung zur Übung jetzt mit PIN:</b> Jede Übung bekommt beim Anlegen eine PIN, die gilt, bis sie neu erzeugt wird (aufgeklappte Übung → Anmelde-PIN). Wer sich per QR-Code anmeldet, braucht sie. Die Anmeldungen warten in der Übung, bis die Übungsleitung sie übernimmt oder ablehnt; erst dann entsteht ggf. die Person im Personenstamm. Die Anmeldung legt keine Übung mehr an. Die PIN steht groß in der Übungsliste.",
    ],
  },
  {
    date: "2026-11-21",
    version: "2026-11-21.4",
    items: [
      "<b>Anmeldung zur Übung per QR-Code:</b> Unter Einsätze → Übungen gibt es einen QR-Code zum Aushängen. Wehrmitglieder tragen sich damit ohne Benutzerkonto nur mit ihrem Namen für die Übung des Tages ein. Gibt es noch keine Übung für den Tag, legt die erste Anmeldung „Übung TT.MM.JJJJ“ an – sie muss danach bearbeitet werden.",
    ],
  },
  {
    date: "2026-11-21",
    version: "2026-11-21.3",
    items: [
      "<b>Sicherer Anmeldelink:</b> Superadmins legen je Verbandsgemeinde eine Subdomain fest (Einstellungen → Wehren &amp; VGs). Anmeldelinks führen nur noch auf diese festgelegte Adresse (oder die Hauptadresse), nie auf eine Adresse aus der Anfrage. Eine Wehr lässt sich nicht mehr verschieben, solange Personen Rollen der bisherigen VG haben – diese Rollen müssen zuerst entzogen werden.",
    ],
  },
  {
    date: "2026-11-21",
    version: "2026-11-21.2",
    items: [
      "<b>Verbandsgemeinde löschen:</b> Superadmins können unter Einstellungen → Wehren &amp; VGs eine VG ohne Wehren löschen. Zuordnungen und Rollen der VG werden dabei entfernt.",
    ],
  },
  {
    date: "2026-11-21",
    items: [
      "<b>Übungen übersichtlicher:</b> „Übung erfassen“ steht jetzt als eigener Knopf oben neben „Bericht einlesen“. Die Übungen stehen wie die Einsätze in einer aufklappbaren Liste (Einsätze → Übungen, mit Balken für die Teilnehmerzahl und Bearbeiten); Personal → Übungen zeigt die Teilnahme je Person, ebenfalls aufklappbar. Den Übungsleiter schlägt die App beim Tippen aus dem Personenstamm vor.",
      "<b>Personenstamm in den Einstellungen:</b> Einstellungen → Personen (für die Wehrführung): Personen anlegen, Schreibweisen korrigieren, Doppelte wie „Rott, Michael“ und „Röttgen, Michael“ zusammenführen, Ausgetretene kennzeichnen und bei einem Wechsel in eine andere Wehr der Verbandsgemeinde übergeben. Ähnliche Einträge werden markiert, so zeigt die Liste auch, ob alle Namen richtig erkannt wurden.",
    ],
  },
  {
    date: "2026-11-20",
    version: "2026-11-20.3",
    items: [
      "<b>Übungsdienste:</b> Übungen ohne BKS-Bericht lassen sich jetzt erfassen (Knopf „Übung erfassen“): Datum, Thema, Beginn und Ende (auch über mehrere Tage), optional Kategorie, Ort, Ausbilder/in und Notizen. Die Teilnehmer übernimmst du per Klick aus dem Personenstamm. Unter Personal → Übungen siehst du die Teilnahmen je Person. Neue Rolle „Ausbilder/in“ nur für Übungen. Der Excel-Export enthält ein eigenes Blatt „Übungen“. <b>Übungen zählen in keiner Auswertung.</b>",
    ],
  },
  {
    date: "2026-11-20",
    version: "2026-11-20.2",
    items: [
      "<b>Excel-Auswertung:</b> Der Excel-Export in der Auswertung („Auswertung (Excel)“) enthält jetzt alles auf einen Blick: Kennzahlen je Wehr, Statistik, Eintreffen und Zeiten, Belastung, Abbrüche und Anlagen, Fahrzeuge und Atemschutz, Brand und Rettung, bei Berechtigung das Personal – dazu die vollständige Liste aller Einsätze und aller Einsatzfahrzeuge zum Filtern und Weiterrechnen.",
    ],
  },
  {
    date: "2026-11-20",
    items: [
      "<b>Rechtliches:</b> Im Fußbereich (und auf der Anmeldeseite) stehen jetzt Impressum, Datenschutzerklärung und Erklärung zur Barrierefreiheit.",
    ],
  },
  {
    date: "2026-11-18",
    items: [
      "<b>Anmeldung:</b> Die Anmelde-Mail kommt jetzt im Aussehen deiner Wehr (Farbe, Logo, Name). Zusätzlich zum Link enthält sie einen 8-stelligen Code, den du auf der Anmeldeseite eingeben kannst – praktisch, wenn du die Mail auf dem Handy liest, dich aber am Computer anmelden willst. Code und Link gelten 15 Minuten und nur einmal.",
    ],
  },
  {
    date: "2026-11-16",
    version: "2026-11-16.9",
    items: [
      "<b>Einstellungen:</b> Bei „Orte &amp; Zeitgrenzen“ schlägt die Ortsliste jetzt Orte und Ortsteile aus den eingelesenen Berichten vor, wie bei den Fahrzeugen.",
    ],
  },
  {
    date: "2026-11-16",
    version: "2026-11-16.9a",
    items: [
      "<b>Farben:</b> Schrift und Diagramme sind jetzt warmes Grau statt kaltem Anthrazit und passen besser zu Bordeaux und Sand.",
    ],
  },
  {
    date: "2026-11-16",
    version: "2026-11-16.8",
    items: [
      "<b>Auswahl:</b> Die Auswahl oben ist jetzt nach Verbandsgemeinde gruppiert; darunter stehen die Gesamtansicht und die Wehren.",
    ],
  },
  {
    date: "2026-11-16",
    version: "2026-11-16.7",
    items: [
      "<b>Import:</b> Berichte aus allen Landkreisen und kreisfreien Städten in Rheinland-Pfalz werden erkannt, nicht nur aus dem Kreis Neuwied. Die Kennung der VG beginnt mit dem Kreis, z. B. „MYK.ABC“.",
    ],
  },
  {
    date: "2026-11-16",
    version: "2026-11-16.6",
    items: [
      "<b>Verwaltung:</b> Die Auswahl oben ist nach Verbandsgemeinde gegliedert, die Benutzerliste lässt sich auf eine VG oder Wehr eingrenzen. Heißen Wehren in zwei VGs gleich, bildet die Verwaltung den Kurznamen selbst (mit VG-Zusatz).",
      "<b>Verwaltung (Superadmin):</b> „Wehren &amp; VGs“ zeigt links alle Verbandsgemeinden mit Suche, rechts Stammdaten, Wehren und Zugriffe der gewählten VG. Wehren verschieben und archivieren fragt jetzt nach; Änderungen stehen im Protokoll.",
    ],
  },
  {
    date: "2026-11-16",
    version: "2026-11-16.4",
    items: [
      "<b>Einsätze:</b> In der Gesamtansicht der Verbandsgemeinde lässt sich die Einsatzliste jetzt wie die Auswertungen auf einzelne Wehren eingrenzen.",
    ],
  },
  {
    date: "2026-11-16",
    version: "2026-11-16.3",
    items: [
      "<b>Aufgeräumter Kopf:</b> Der aktive Reiter ist jetzt deutlich hervorgehoben, Beschriftungen und Untertitel im Kopf entfallen, der Titel wird nicht mehr abgeschnitten.",
      "<b>Einfachere Einstellungen:</b> Die Wehr wählst du nur noch im Kopf und im Auswahlfeld der Einstellungen; die zusätzlichen Knöpfe zum Wechseln entfallen.",
    ],
  },
  {
    date: "2026-11-16",
    version: "2026-11-16.2",
    items: [
      "<b>Rollen wie im BKS-Portal:</b> Neue Funktionen als Rollen: Stellv. Wehrführer/in, Stellv. Wehrleiter/in, Brand- und Katastrophenschutzinspekteur/in (und Stellvertretung), Sachbearbeiter/in Brand- u. KatS bzw. Feuerwehr, FEZ der VG sowie Leitstellenleitung und -personal. „Erfasser“ heißt jetzt „Bearbeiter/in Einsatzberichte“. Die Rechte bestehender Zuordnungen ändern sich nicht. Die Funktionsrollen der VG gibt es in drei Stufen: Sachbearbeitung (Einsätze und Personen bearbeiten), Leitung (zusätzlich Freigabe, Einstellungen, Benutzer) und Wehrleiter/in (zusätzlich Gebühren, AVV, Rollenpflege).",
      "<b>Aufgabenträger:</b> Eine VG ist jetzt Verbandsgemeinde, kreisfreie Stadt, Landkreis oder Leitstelle (Einstellungen → Verbandsgemeinden). Die Art bestimmt, welche Rollen dort vergeben werden können.",
      "<b>Personen in Rollen der VG:</b> Anwesenheit und Personal lassen sich jetzt auch einer Rolle der VG geben. Die neuen Funktionsrollen und Wehrleiter/in (samt Stellvertretung) haben dieses Recht; „Statistik VG“ weiterhin nicht.",
    ],
  },
  {
    date: "2026-11-16",
    items: [
      "<b>openEinsatzstatistik:</b> Die Anwendung heißt jetzt so und ist freie Software (AGPL-Lizenz). Unten auf jeder Seite steht ein Link zum Quellcode.",
      "<b>Neue Standardfarben:</b> Ohne eigene Wehrfarbe erscheint die Oberfläche jetzt in Bordeaux mit Sand für Tabellen, wie in den Schulungsunterlagen des Landes. Hinweise und Fehler sind signalorange. Wehren mit eigener Farbe sehen nur die neuen Hinweisfarben.",
      "<b>Eigene Schrift:</b> Die Oberfläche nutzt jetzt die Systemschriften (wie das BKS-Portal). Unter Einstellungen → Farben und Logos kann jede Wehr eine eigene Schriftdatei hochladen.",
      "<b>Neues Zeichen:</b> Ohne eigenes Wehr-Logo zeigt die Anwendung jetzt das Zeichen von openEinsatzstatistik (drei Balken mit Flamme) in Kopfzeile, Fußzeile und Browser-Tab. Die Anmeldeseite und die Gesamtansicht der Verbandsgemeinde sind in Stahlblau gehalten.",
    ],
  },
  {
    date: "2026-11-14",
    version: "2026-11-14.6",
    items: [
      "<b>Einsatzliste:</b> Die Liste zeigt zuerst 25 Einsätze; „Weitere anzeigen“ lädt die nächsten. Beim Drucken erscheinen alle.",
      "<b>Auswertungen:</b> Wo Angaben ganz fehlen, steht ein Satz mit Weg zu den betroffenen Einsätzen statt leerer Kacheln. Die Diagramme sind jetzt grau; das Rot der Wehr bleibt für Erreichungsgrad und Hervorhebungen.",
      "<b>Kopf und Handy:</b> Der Seitentitel bleibt bis 1560 px Breite einzeilig. Auf Touchgeräten sind Auswahlfelder, Sortierknöpfe und Links 44 px hoch.",
      "<b>Fehler beim Laden:</b> Die Meldung nennt, was nicht geladen werden konnte, und wie es weitergeht. Eine fehlerhafte Fahrzeugzeit bringt nicht mehr die ganze Auswertung zum Absturz.",
    ],
  },
  {
    date: "2026-11-14",
    version: "2026-11-14.5",
    items: [
      "<b>Personal:</b> Die Tabelle lässt sich jetzt auch mit der Tastatur sortieren und aufklappen (Pfeil rechts zeigt, dass sich eine Zeile öffnet). Die Balken sind schlanker, die Zahl steht vor dem Balken. Auf dem Handy zeigt jede Zeile Beteiligung und Stunden unter dem Namen.",
      "<b>Auswertungen:</b> In „Wo entsteht die Zeit?“ sind Median und „90 % höchstens“ getrennte, farblich unterscheidbare Balken mit Legende. Sind alle Angaben vollständig, steht dort ein Satz statt sechs gleich langer Balken. Zahlen im Fließtext sind eindeutig lesbar (111 statt „III“).",
    ]
  },
  {
    date: "2026-11-14",
    version: "2026-11-14.4",
    items: [
      "<b>Einlesen: erst das Wichtige.</b> Die Vorschau zeigt Prüfhinweise, die Anwesenden mit neuen Personen und eine Zeile zum Einsatz (Stichwort, Ort, Zeit, Einheitsführung, Fahrzeuge, Eintreffen). Alle Felder, Zeiten und Fahrzeuge stehen dahinter unter „Alle Felder“ und lassen sich dort wie bisher ändern.",
      "<b>Fahrzeuge als Zeitstrahl:</b> Im Einsatzdetail zeigt ein Zeitstrahl je Fahrzeug Ausrücken und Anfahrt bis zum Eintreffen, mit der Zeitgrenze als gestrichelter Linie. Ein Umschalter „Zeitstrahl / Tabelle“ bringt die genaue Tabelle zurück; die Wahl bleibt erhalten.",
      "<b>Eine gesammelte Hilfe:</b> Die vielen ?-Symbole an Feldern und Kennzahlen entfallen. Das ? im Kopf öffnet die Hilfe passend zur gerade offenen Ansicht und enthält alle Erklärungen."
    ]
  },
  {
    date: "2026-11-14",
    version: "2026-11-14.3",
    items: [
      "<b>Mehrere Berichte einlesen:</b> Zuerst ist nur der erste Bericht aufgeklappt, die übrigen zeigen ihr Statusband und öffnen sich per Klick. Nach „In Statistik übernehmen“ springt die Ansicht zum nächsten offenen Bericht; „Nächster offener Bericht“ und „2 von 3 übernommen“ stehen in der Statuszeile.",
      "<b>Sammelübernahme mit neuen Personen:</b> Berichte ohne Prüfhinweise lassen sich auch dann gemeinsam übernehmen, wenn neue Personen darin vorkommen. Vorher nennt ein Dialog, wer angelegt wird.",
      "<b>Einsatz bearbeiten:</b> Das Formular ist wie die Vorschau gegliedert; seltene Angaben liegen unter „Weitere Angaben“. Eine fehlende Einheitsführung ist jetzt gelb markiert und mit „fehlt“ beschriftet.",
      "<b>Ruhigerer Kopf:</b> Der Seitentitel bricht nicht mehr um, die Kopfzeile bleibt in allen Ansichten gleich hoch.",
      "<b>Übersicht:</b> Fehlende Angaben stehen in einer Aufgabe gebündelt, leere Zeitfenster sind eine Zeile statt sechs Striche. Diagrammachsen für Zählwerte zeigen nur ganze Zahlen.",
      "<b>Kleinigkeiten:</b> Beginn und Ende im Detail zeigen bei fehlender Angabe nur einen Strich, „Quelle“ endet nicht mehr mit einem hängenden Punkt, die Überschriftenebenen stimmen auch nach dem Wechsel der Ansicht."
    ]
  },
  {
    date: "2026-11-14",
    version: "2026-11-14.2",
    items: [
      "<b>Zahlen besser lesbar:</b> Ziffern in Tabellen, Kennzahlen, Chips und Eingabefeldern verwechseln Eins und großes I sowie Null und O nicht mehr.",
      "<b>Einlesen übersichtlicher:</b> In der Vorschau stehen zuerst die Angaben, die jeder Bericht hat. Seltene Angaben (Abbruch, Brandverlauf, gerettete und verletzte Personen) sind unter „Weitere Angaben“ eingeklappt und öffnen sich, sobald der Bericht etwas enthält. „In Statistik übernehmen“ bleibt am unteren Rand sichtbar.",
      "<b>Leere Auswertungen:</b> Ohne Einsätze oder ohne Zeitangaben erklärt die Auswertung, was fehlt, statt leerer Diagramme.",
      "<b>Handy:</b> Der Kopf braucht weniger Platz, und die Reiterleiste zeigt am Rand, dass sie weiter läuft.",
      "<b>Screenreader:</b> Diagrammsäulen haben Namen, Tabellenköpfe im Einlesen-Fenster sind zugeordnet, Überschriften springen nicht mehr."
    ]
  },
  {
    date: "2026-11-14",
    items: [
      "<b>Bedienung per Tastatur besser sichtbar:</b> Der Fokusrahmen ist im roten Kopf weiß und in Eingabefeldern deutlich zu erkennen. Rahmen von Eingabefeldern sind kräftiger.",
      "<b>Handy und Tablet:</b> Knöpfe, Filter, Kontrollkästchen und das ?-Symbol lassen sich auf Touchgeräten leichter treffen."
    ]
  },
  {
    date: "2026-11-13",
    version: "2026-11-13.2",
    items: [
      "<b>Sammelübernahme sicherer:</b> Ein Doppelklick sendet keinen Bericht zweimal. Bei einem Fehler hält die Übernahme an, der Fehler steht am betroffenen Bericht, die Meldung nennt ihn, und der Knopf ist danach wieder bedienbar.",
      "<b>Verspätetes Eintreffen:</b> Zu späte Zeiten sind jetzt zusätzlich mit einem Symbol gekennzeichnet und in einem eigenen Ockerton gesetzt, nicht mehr im Rot der Wehr. Bildschirmleser lesen „nicht innerhalb von 10 Minuten“ mit.",
      "<b>Rückgängig beim Löschen:</b> Die Frist beträgt 15 Sekunden und steht still, solange der Mauszeiger oder die Tastatur auf der Meldung liegt. Mehrere Löschungen hintereinander bleiben einzeln rückgängig zu machen (Strg+Z).",
      "<b>Stichwortsuche:</b> Die Vorschlagsliste wird Bildschirmlesern als Auswahlfeld mit Trefferzahl und markiertem Eintrag angesagt.",
    ],
  },
  {
    date: "2026-11-13",
    items: [
      "<b>Berichte einlesen klarer:</b> Das Band über jedem Bericht sagt jetzt mit Wort und Symbol, ob der Bericht <i>bereit</i>, <i>zu prüfen</i> oder <i>übernommen</i> ist. Rot erscheint nur noch bei Fehlern. Was geprüft werden muss (Hinweise, Abweichungen, neue Personen), steht oben in der Karte; neue Personen sind mit „neu“ gekennzeichnet.",
      "<b>Sammelübernahme:</b> Berichte ohne Hinweise, neue Personen und Abweichungen lassen sich mit einem Klick gemeinsam übernehmen. Die übrigen bleiben zur Prüfung stehen.",
      "<b>Rückfragen und Fehlermeldungen:</b> Statt der Browser-Fenster erscheinen eigene Dialoge, deren Knöpfe sagen, was passiert („Vorschauen verwerfen“). Fehlermeldungen nennen den betroffenen Bericht, was nicht gespeichert wurde und wie es weitergeht; Ihre Eingaben bleiben stehen.",
      "<b>Bedienung mit Tastatur und Bildschirmleser:</b> Spaltenköpfe der Einsatzliste sind echte Knöpfe, der aktive Reiter wird angesagt, Meldungen unten werden vorgelesen, und jede Ansicht hat einen eigenen Titel im Browser-Tab.",
    ],
  },
  {
    date: "2026-10-16",
    items: [
      "<b>Kostenersatz:</b> Abgerechnet werden nur noch die ausgerückten und eingesetzten Fahrzeuge und die auf ihnen eingetragene Mannschaftsstärke. Anwesende im Feuerwehrhaus und Fahrzeuge, die nicht eingesetzt wurden („nur bereit“), kosten nichts; dazu erscheint ein Hinweis.",
    ],
  },
  {
    date: "2026-10-15",
    items: [
      "<b>Berichte einlesen:</b> Ein Upload darf höchstens 100 MB groß sein (Berichte und ZIP-Inhalt zusammen) – bei größeren Mengen bitte in Teilen hochladen. Liest gerade jemand anderes Berichte ein, erscheint ein Hinweis, kurz zu warten; danach einfach erneut einlesen.",
      "<b>Rollen:</b> Wer Rollen anlegt oder ändert, kann darin nicht mehr Rechte vergeben, als er selbst hat oder über seine Verteilung ohnehin erreichen kann.",
    ],
  },
  {
    date: "2026-10-14",
    version: "2026-10-14.3",
    items: [
      "<b>Berichte abgleichen übersichtlicher:</b> Jede Zeile zeigt die Befunde jetzt auf einen Blick (z. B. „Bericht fehlt: Wehr“), mit <i>Geprüft</i> direkt in der Zeile. <i>Alle bestätigen</i> vermerkt alle offenen Befunde auf einmal als geprüft. „Einsatz öffnen“ springt direkt zum Einsatz in der Einsatzliste.",
      "<b>Einsätze: „Zu erledigen“:</b> Neuer Filter für Einsätze mit Prüfhinweisen, fehlender Nummer oder einem offenen Hinweis an die Wehr. Betroffene Einsätze tragen in der Liste einen Punkt, der Grund steht im Tooltip.",
    ],
  },
  {
    date: "2026-10-14",
    version: "2026-10-14.2",
    items: [
      "<b>Handarbeit bleibt erhalten:</b> Wird ein Bericht erneut eingelesen und der Einsatz aktualisiert, überschreibt er keine Angaben mehr, die Sie von Hand geändert haben (Felder, Fahrzeugzeiten, Anwesenheit). Das gilt auch, wenn der Bericht einen Wert gar nicht enthält oder die Anwesenheitsliste leer ist. In der Vorschau steht dann „bleibt wie erfasst“. Möchten Sie den Berichtswert doch, tragen Sie ihn in der Vorschau ein.",
      "<b>Neue Auswertungen unter „Auswertungen“:</b> <i>Abbrüche &amp; Anlagen</i> (warum Einsätze abgebrochen wurden, Fehlalarme, Brandmeldeanlagen je Anlage bzw. Objekt), <i>Fahrzeuge &amp; Atemschutz</i> (Alarmierungen, Ausfahrten und tatsächliche Einsätze je Fahrzeug, Einsatzstunden, Geräteträger und Minuten unter Atemschutz) und <i>Brand &amp; Rettung</i> (Zeit bis „Brand unter Kontrolle“ und „Feuer aus“, Innen-/Außenangriff, Brandwachen, Menschenrettung und Verletzte).",
      "<b>Personal:</b> Neue Spalten für Einsätze unter Atemschutz und Atemschutzminuten sowie je Person die besetzten Funktionen (Einheitsführer, Maschinist, Angriffstrupp …) im aufgeklappten Eintrag.",
      "<b>Mehr aus dem BKS-Bericht:</b> Objekt, Nummer der Brandmeldeanlage, Einsatztaktik, Brandzeiten, Menschenrettung und Verletzte, ob ein Fahrzeug eingesetzt war, sowie Atemschutz je Person werden übernommen und stehen im Einsatz (auch bearbeitbar). <b>Bereits erfasste Einsätze:</b> den Bericht erneut einlesen und aktualisieren, damit die neuen Angaben übernommen werden – bis dahin zählen sie als „nicht angegeben“, nie als null.",
    ],
  },
  {
    date: "2026-10-14",
    items: [
      "<b>Abgebrochene Einsätze:</b> Der „Einsatzabbruch“ aus dem BKS-Bericht wird jetzt übernommen und steht im Einsatz (auch bearbeitbar). Fehlt die Eintreffzeit und ist ein Abbruch hinterlegt, gilt der Einsatz in „Eintreffen und verfügbare Kräfte“ als rechtzeitig eingetroffen. <b>Bereits erfasste Einsätze:</b> den Bericht erneut einlesen und aktualisieren, damit der Abbruch übernommen wird.",
      "<b>BKS-Portal:</b> Der Link zum Bericht öffnet jetzt direkt den richtigen Bereich im Portal.",
      "<b>Hilfetexte:</b> Orte werden in den Hilfetexten nicht mehr namentlich genannt. Welche Orte zum Ausrückebereich zählen, legt die Verwaltung unter <i>Einstellungen → Orte &amp; Zeitgrenzen</i> fest.",
    ],
  },
  {
    date: "2026-10-05",
    items: [
      "<b>Sicherer abmelden:</b> „Abmelden“ beendet die Sitzung jetzt auch auf dem Server – ein kopiertes Anmelde-Cookie ist danach wertlos. Superadmins sehen unter <i>Einstellungen → Sitzungen</i>, wer angemeldet ist, und können einzelne Sitzungen, alle einer Person oder alle anderen beenden. <b>Einmalig nach dem Update:</b> alle melden sich neu an.",
    ],
  },
  {
    date: "2026-10-04",
    items: [
      "<b>Kostenersatz leichter finden:</b> Unter „Einsätze“ gibt es jetzt den eigenen Unterreiter <i>Kostenersatz</i> (Verbandsgemeinde-Ansicht). Dort einen Einsatz wählen und die Kosten berechnen – nicht mehr nur versteckt im aufgeklappten Einsatz unter „Berichte abgleichen“.",
      "<b>Neu geordnet:</b> Die Reiter heißen jetzt <i>Übersicht</i>, <i>Einsätze</i>, <i>Auswertungen</i>, <i>Personal</i> und <i>Einstellungen</i>. „Berichte abgleichen“ (früher Prüfprotokoll) ist ein Unterreiter von „Einsätze“, „Datenschutz &amp; Vertrag“ (früher Auftragsverarbeitung) steht unter „Einstellungen“. Die Auswahl oben heißt „Feuerwehr / Verbandsgemeinde“ (früher „Ansicht“ bzw. „Wehrleitung“). Gespeicherte Links funktionieren weiter.",
      "<b>Verständlichere Begriffe:</b> Azeit heißt jetzt <i>Ausrückdauer</i>, Ezeit <i>Zeit bis zum Eintreffen</i>, EHF <i>Einheitsführung</i>, „Kameraden“ <i>Einsatzteilnahmen</i> (Reiter „Personal“). Das gilt auch im Excel-Export.",
      "<b>Ehrlicher benannt:</b> Der „Feuerwehrbedarfsplan Pos. 8.4“ heißt <i>Eintreffen und verfügbare Kräfte</i>. Die Karte zeigt, wie oft das erste eigene Fahrzeug rechtzeitig eintraf, und zählt die Personen – sie ersetzt keinen Bedarfsplan und prüft keine Funktionen oder Qualifikationen. Die Hilfe erklärt, was sie aussagt.",
      "<b>Übersicht:</b> Jahreskennzahlen, offene Aufgaben (Einsätze mit Prüfhinweisen oder fehlenden Angaben – ein Klick zeigt sie in der Liste) und die Datenvollständigkeit. Kennzahlen nennen jetzt, für wie viele Einsätze sie berechnet werden konnten („42 von 57 Einsätzen auswertbar“); Fehlendes zählt nie als null.",
      "<b>Zeiten &amp; Kräfte:</b> Ausrückdauer, Anfahrtdauer je Fahrzeug und Zeit bis zum Eintreffen mit Median und 90. Perzentil, Kräfteaufbau nach 5, 10 und 15 Minuten sowie die Zeiten nach Tageszeit und Ort. Zeilen mit weniger als 5 Einsätzen sind gekennzeichnet. Wie „Eintreffen und verfügbare Kräfte“ nur sichtbar, wenn freigegeben.",
      "<b>Belastung:</b> Lange, nächtliche und Wochenend-Einsätze mit Stunden, Verteilung der Einsatzdauer und zeitliche Überschneidung von Einsätzen.",
      "<b>Viele Berichte auf einmal:</b> Größere Mengen (z. B. ein ZIP mit allen Berichten des Jahres) brechen nicht mehr mit einem Zeitfehler ab. Die Berichte werden im Hintergrund und schneller gelesen; die Anzeige zeigt, wie viele schon gelesen sind.",
    ],
  },
  {
    date: "2026-10-03",
    items: [
      "<b>Aus der Auswertung in die Liste:</b> Ein Klick auf einen Balken oder eine Säule (Monat, Wochentag, Uhrzeit, Ort, Art, Alarmstufe, Wehr) oder auf die Zahlen im Bedarfsplan zeigt genau diese Einsätze.",
      "<b>Einsatzliste:</b> Spalten sortierbar, neuer Filter „Prüfhinweise“ für unvollständige Einsätze, Filter und Suche bleiben beim Neuladen erhalten und lassen sich als Link weitergeben. Im geöffneten Einsatz blättern „Vorheriger“ und „Nächster“.",
      "<b>Nichts mehr verlieren:</b> Bei ungespeicherten Änderungen an einem Einsatz fragt die App vor dem Wechsel von Reiter, Jahr oder Wehr. Ein gelöschter Einsatz lässt sich einige Sekunden lang mit „Rückgängig“ zurückholen.",
      "<b>Schneller:</b> Tastenkürzel (<kbd>/</kbd> Suche, <kbd>i</kbd> Einlesen, <kbd>j</kbd>/<kbd>k</kbd> blättern, <kbd>e</kbd> bearbeiten, <kbd>?</kbd> Übersicht). Berichte lassen sich auf das ganze Fenster ziehen.",
      "<b>Verwaltung:</b> Fahrzeugtabellen kompakt oder mit allen Spalten und mit Suche, Stichworte mit Filter „nur Abweichungen“, feste Tabellenköpfe beim Scrollen. Der zuletzt offene Bereich wird gemerkt.",
      "<b>Einstellungen für die ganze VG:</b> Bei gewählter Wehrleitung pflegen Sie Fahrzeuge, BKS-Kennung, Orte, Bedarfsplan, Farben und Stichworte einmal für alle Wehren der VG – Fahrzeuge aller Wehren in einer Tabelle, Standort und Ausrückebereich je Wehr in einer Übersicht. Eine Wehr übernimmt die Vorgaben und kann bei sich abweichen; die Verwaltung zeigt an jedem Wert „von der VG“ oder „abweichend“. Der Bereich „Fahrzeuge der VG“ ist in „Fahrzeuge“ aufgegangen.",
      "<b>Verwaltung:</b> Ein Klick auf einen Bereich wechselt nicht mehr zwischen Wehr und Wehrleitung; gewechselt wird nur über die Auswahl oben rechts.",
      "<b>Orte ohne Namensanfang:</b> Unter „Orte & Bedarfsplan“ genügt der Ortsname. Ein Einsatz gehört zu dem Ort, mit dessen Namen der Einsatzort beginnt (z. B. „Musterstadt-Nord“ → Musterstadt).",
      "<b>BKS-Kennung vereinfacht:</b> Es genügt die Einheit aus der Kopfzeile des Berichts (z. B. „FW NR#.ABC 02“); die Funkrufnamen der eigenen Fahrzeuge leitet die App daraus ab. Das Testfeld nimmt jetzt beliebigen Text aus einem Bericht, auch einzelne Funkrufnamen.",
      "<b>Berichte prüfen:</b> Auch Stammdatensätze und Weiterleitungen werden erst nach Ihrer ausdrücklichen Bestätigung gespeichert. Schließen verwirft offene Vorschauen, nicht bereits bestätigte Berichte.",
      "<b>Abgleich:</b> Änderungen an Beschreibung, Leitstellen-Nummer, Anwesenheit und Sekunden werden genauer erkannt.",
      "<b>Smartphone:</b> Die Aktionen im Kopfbereich können umbrechen und bleiben erreichbar.",
      "<b>Kostenersatz:</b> Ohne zum Einsatztag gültige Gebührenordnung erfolgt keine automatische Auswahl einer späteren Fassung.",
      "<b>Gemeinsames Bearbeiten:</b> Die Oberfläche erkennt inzwischen geänderte Einsätze und verhindert das Überschreiben eines neueren Standes.",
      "<b>Auswertung:</b> Fehlende Anwesenheit wird als unvollständige Datengrundlage kenntlich gemacht. Der Kennzahlen-Export berücksichtigt Auswahl und Frist.",
      "<b>Importhinweise:</b> Hinweise aus dem ursprünglichen Bericht sind als historische Hinweise gekennzeichnet.",
      "<b>Aktueller Datenstand:</b> Fehlende Einsatzzeiten und Anwesenheiten werden unabhängig von der Importhistorie erneut geprüft. Die Leitstellen-Nummer lässt sich im Formular korrigieren.",
      "<b>Nachverarbeitung:</b> Offene zentrale Importarbeiten werden automatisch wiederholt und angezeigt. Bereits gespeicherte Einsätze müssen nicht erneut importiert werden.",
      "<b>Ladefehler:</b> Mit „Erneut versuchen“ bleibt die Ansicht nutzbar.",
    ],
  },
  {
    date: "2026-10-02",
    items: [
      "<b>Einsatz bearbeiten:</b> Ausrücken und Eintreffen zeigen die Sekunden. Beim Speichern bleiben die Zeiten aus dem Bericht genau erhalten.",
      "<b>Kameraden mit gleichem Nachnamen</b> (z. B. Geschwister) werden beim Einlesen nicht mehr zusammengelegt.",
      "<b>Bericht übernehmen</b> geht je Bericht nur einmal – ein Doppelklick legt keinen zweiten Einsatz an. Einen erfassten Einsatz aktualisiert, wer Einsätze bearbeiten darf.",
      "<b>Einstellungen:</b> Ist inzwischen ein Fahrzeug dazugekommen (z. B. beim Einlesen), bittet die App, die Seite neu zu laden, statt es zu überschreiben. Der Tag darf bis 24 Uhr gehen.",
      "<b>Hochladen:</b> höchstens 200 MB auf einmal, größere Mengen bitte in Teilen.",
      "<b>Bearbeiten und Vorschau:</b> Eingaben bleiben erhalten, wenn man währenddessen sucht, filtert, eine andere Zeile aufklappt oder einen anderen Bericht übernimmt.",
      "<b>EHF und Einsatzleiter</b> sieht nur, wer auch die Anwesenheit sehen darf.",
      "<b>Kostenersatz:</b> Ersatzfahrzeuge werden nach ihrem eigenen Fahrzeugtyp berechnet, lange Einsätze mit den vollen Stunden. Ein Hinweis erscheint, wenn der Einsatz vor dem Gültigkeitsbeginn der Gebührenordnung liegt.",
      "<b>Nummerierung nach Datum:</b> Ein Einsatz lässt sich in ein anderes Jahr verschieben.",
      "<b>Rollen selbst gestalten:</b> Unter Verwaltung → <b>Rollen</b> steht, welche Rolle was darf. Der Wehrleiter kann eigene Rollen für seine VG anlegen – zum Beispiel einen „Gruppenführer“, der Einsätze einliest und bearbeitet, aber nicht löscht.",
      "<b>Feinere Rechte:</b> Ansehen, Exportieren, Einlesen, Bearbeiten und Löschen von Einsätzen sind getrennte Rechte. Schaltflächen, die man nicht nutzen darf, sind ausgeblendet.",
      "<b>Mehrere Rollen</b> je Person sind möglich. Unter Verwaltung → Benutzer zeigt <b>Rechte</b>, was jemand darf und woher; das <b>Protokoll</b> zeigt, wer wann Rollen vergeben oder geändert hat.",
      "<b>Hilfe passend zur Ansicht:</b> Das <b>?</b> im Kopf öffnet die Hilfe direkt beim Thema der aktuellen Seite – auch im Fenster „Bericht einlesen“ und in jedem Bereich der Verwaltung.",
      "<b>Neuigkeiten</b> und <b>Feedback</b> im Hilfefenster: Hier steht, was neu ist. Fragen, Fehler und Wünsche gehen direkt an den Betreiber.",
      "<b>Anwesenheit</b> sehen nur noch Wehrführer und Erfasser. Der Wehrleiter sieht die Zahl der Personen, aber keine Namen.",
      "<b>Wehrleitung:</b> Die Verwaltung zeigt alle Fahrzeuge der VG. Sie lassen sich einer Wehr zuordnen.",
      "<b>Fahrzeugliste:</b> Den Fahrzeugtyp liest die App aus dem Funkrufnamen. Doppelte Fahrzeuge entstehen nicht mehr.",
      "<b>Excel-Export</b> aus dem BKS-Portal lässt sich wie die PDF einlesen.",
      "Fahrzeuge erscheinen mit dem <b>vollen Funkrufnamen</b> aus dem Bericht.",
      "<b>Kostenersatz</b> nach der Gebührenordnung der VG, berechnet je Einsatz über alle beteiligten Wehren.",
      "<b>Einsatznummern</b> wie im BKS-Portal oder nach Datum durchnummeriert. Der <b>Bedarfsplan</b> lässt sich für alle Benutzer freigeben.",
      "<b>Einsatz bearbeiten:</b> Fahrzeuge, Stärke und Anwesenheit lassen sich ändern. Unter „Kameraden“ steht, bei welchen Einsätzen jemand dabei war.",
      "<b>Prüfprotokoll</b> für den Wehrleiter: gleicht Berichte mehrerer Wehren zu einem Einsatz ab. Berichte einer anderen Wehr werden an diese weitergegeben.",
      "Ein erneut eingelesener Bericht <b>aktualisiert</b> den erfassten Einsatz. Jeder Einsatz hat einen Link ins BKS-Portal.",
      "<b>Verwaltung</b> für Wehrführer: Fahrzeuge, Orte, Bedarfsplan, Stichworte, Farben, Logos und Benutzer.",
      "<b>Gesamtansicht</b> aller Wehren einer Verbandsgemeinde für Wehrleitung und Statistik VG.",
    ],
  },
  {
    date: "2026-10-01",
    items: [
      "<b>Stichwortsuche:</b> Das Stichwort findet sich auch über das Meldebild der AAO, z. B. „Ölspur“. „B207“ wird wie „B2.07“ erkannt.",
      "<b>EHF</b> per Klick aus der Anwesenheit wählen. Neues Diagramm <b>Verlauf</b> mit den Einsätzen je Monat über mehrere Jahre.",
      "Berichte ohne Prüfhinweise übernimmt die App direkt, angezeigt werden nur die zu prüfenden.",
      "Mehrere Berichte lassen sich als <b>ZIP-Datei</b> auf einmal einlesen.",
      "<b>Anmeldung per E-Mail-Link</b>, ohne Passwort.",
    ],
  },
  {
    date: "2026-09-30",
    items: [
      "Erste Version: Einsatzberichte einlesen, Auswertung mit Bedarfsplan, Einsatzliste mit Excel-Export, Kameraden und Online-Hilfe.",
    ],
  },
];
