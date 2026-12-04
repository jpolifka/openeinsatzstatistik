"use strict";

// Atemschutz-Dokumentation (Hauptreiter „Atemschutz“, nach app.js geladen, trägt sich in VIEWS ein):
// „Meine Einträge“ zeigt nur die eigenen Daten der angemeldeten Person (Einsatz, Übung unter Einsatzbedingungen, Übung,
// Streckendurchgang, G26.3) und den druckbaren Atemschutzpass. Die Person bestimmt der Server aus der angemeldeten E-Mail –
// die eigene Ansicht nennt nie eine Personen-ID. „Auswertung“, „Abzeichnen“ und „Formblatt“ (nur Wehrführung und
// Stellvertretung) zeigen Summen, zeichnen ab und erfassen auch für andere Personen (Einzeleintrag, G26.3, Formblatt).
// Ungültige Eingaben meldet der Server auf Deutsch.
const agt = {
  data: null, year: null, scope: null,        // eigene Daten (GET /api/atemschutz/me)
  form: null,                    // null | Entwurf eines Eintrags (id null = neu)
  candidates: null,              // null | Einsätze/Übungen zum Übernehmen
  summary: null, summaryYear: null,
  cosign: null, cosignYear: null, cosignOpen: false,   // Abzeichnen (Wehrführung)
  person: null,                  // null | Einzelansicht einer Person (Wehrführung: alle Einträge und G26.3)
  pass: null,                    // null | eigener Atemschutzpass
  leadPass: null,                // null | Atemschutzpass der Person in der Einzelansicht (Wehrführung)
  leadMedical: false,            // Wehrführung: Formular „G26.3 eintragen“ in der Einzelansicht offen
  openOnly: false,               // Auswertung: nur Personen mit offenen Pflichtübungen
  sheet: null, sheetFilter: "",  // Formblatt (Wehrführung): Entwurf und Suchtext der Teilnehmerliste
};

const agtThisYear = () => new Date().getFullYear();
const agtToday = () => new Date().toISOString().slice(0, 10);

async function loadAgt() {
  if (agt.scope !== config.scope) { agt.scope = config.scope; agt.form = agt.candidates = null; agt.year = null; agt.summaryYear = null; agt.person = null;
    agt.pass = agt.leadPass = agt.sheet = null; agt.leadMedical = false; }
  agt.data = await api(`/api/atemschutz/me?year=${agt.year || agtThisYear()}`);
  agt.year = agt.data.year || agt.year || agtThisYear();
}

async function loadAgtSummary() {
  agt.summary = await api(`/api/atemschutz/summary?year=${agt.summaryYear || agtThisYear()}`);
  agt.summaryYear = agt.summary.year;
}

async function loadAgtSheet() {
  await loadAgtSummary();
  agt.sheet ||= emptyAgtSheet();
}

async function loadAgtCosign() {
  agt.cosign = await api(`/api/atemschutz/cosign?year=${agt.cosignYear || agtThisYear()}`);
  agt.cosignYear = agt.cosign.year;
}

function agtYearSelect(years, current, attribute) {
  return `<label class="year-select no-print"><span>Jahr</span><select ${attribute} aria-label="Jahr wählen">
    ${years.map((y) => `<option ${y === current ? "selected" : ""}>${y}</option>`).join("")}</select></label>`;
}

/** Tage bis zum Datum (negativ = abgelaufen). */
function agtDaysLeft(iso) {
  return Math.round((new Date(`${iso}T00:00:00`) - new Date(`${agtToday()}T00:00:00`)) / 86400000);
}

function agtValidity(iso) {
  if (!iso) return `<span class="muted">nicht erfasst</span>`;
  const days = agtDaysLeft(iso);
  if (days < 0) return `<span class="warn-text"><b>${formatDate(iso)}</b> – abgelaufen</span>`;
  if (days <= 60) return `<span class="warn-text"><b>${formatDate(iso)}</b> – noch ${plural(days, "Tag", "Tage")}</span>`;
  return `<b>${formatDate(iso)}</b> <span class="muted">(noch ${plural(days, "Tag", "Tage")})</span>`;
}

// ------------------------------------------------------------ Eigene Ansicht
function emptyAgtDraft(kind = "strecke") {
  return { id: null, revision: null, kind, date: agtToday(), time: "19:00", duration: "", place: "", keyword: "",
    startBar: "", endBar: "", external: false, organisation: "", notes: "", source: null, locked: false,
    device: "", reference: "", responsible: "", lead: null };
}

function agtDraftFrom(e) {
  return { id: e.id, revision: e.revision, kind: e.kind, date: e.started_at.slice(0, 10), time: e.started_at.slice(11, 16),
    duration: String(e.duration_min), place: e.place || "", keyword: e.keyword || "", startBar: e.start_bar ?? "",
    endBar: e.end_bar ?? "", external: e.external, organisation: e.organisation || "", notes: e.notes || "",
    source: e.source_kind ? { kind: e.source_kind, id: e.source_id } : null, locked: Boolean(e.source_kind),
    device: e.device || "", reference: e.reference || "", responsible: e.responsible || "", lead: null };
}

function agtPayload(d) {
  const number = (v) => v === "" || v == null ? null : Number(v);
  if (d.source && !d.id) {       // Übernahme: Stichwort, Beginn und Ort holt der Server aus der Statistik
    return { source: d.source, duration_min: number(d.duration), start_bar: number(d.startBar), end_bar: number(d.endBar),
      notes: d.notes, device: d.device, responsible: d.responsible };
  }
  const payload = { kind: d.kind, started_at: `${d.date}T${d.time}`, duration_min: number(d.duration), place: d.place,
    keyword: d.keyword, start_bar: number(d.startBar), end_bar: number(d.endBar), external: d.external,
    organisation: d.external ? d.organisation : null, device: d.device, reference: d.reference, responsible: d.responsible,
    notes: d.notes, revision: d.revision };
  if (d.lead != null) delete payload.notes;      // die Wehrführung sieht und ändert keine Notizen
  return payload;
}

/** Formblatt: ein Eintrag für mehrere Personen (nennt die gewählten Personen, nie E-Mail-Adressen). */
function emptyAgtSheet() {
  return { kind: "uebung_einsatz", date: agtToday(), time: "19:00", duration: "", place: "", keyword: "", device: "",
    responsible: "", sign: false, members: [] };
}

function agtSheetPayload(d) {
  return { kind: d.kind, started_at: `${d.date}T${d.time}`, duration_min: d.duration === "" ? null : Number(d.duration),
    place: d.place, keyword: d.keyword, device: d.device, responsible: d.responsible, member_ids: d.members, sign: d.sign };
}

function agtField(label, name, value, { type = "text", span = "", attributes = "" } = {}) {
  return `<div class="field ${span}"><span><label for="agt-${name}">${label}</label></span>
    <input id="agt-${name}" data-agt="${name}" type="${type}" value="${esc(value)}" ${attributes}></div>`;
}

/** Eintragsformular – eigenes (`ctx.lead` leer) oder das der Wehrführung für eine andere Person (ohne Notiz). */
function agtFormHtml(d, ctx) {
  const { kinds, max, devices, lead } = ctx, fixed = d.locked || (d.source && !d.id);
  const lock = fixed ? "readonly" : "";
  const title = d.id ? "Eintrag bearbeiten" : d.source ? "Aus der Statistik übernehmen" : lead ? `Neuer Eintrag für ${lead}` : "Neuer Eintrag";
  const hint = d.kind === "uebung_einsatz"
    ? `<p class="small muted span-2">Übung unter Einsatzbedingungen (z. B. Brandhaus, Übungscontainer, Heißausbildung): wird einmal im Jahr verlangt und in der Auswertung geprüft.</p>` : "";
  return `<form class="card agt-form" data-agt-form novalidate>
    <h3>${esc(title)}</h3>
    ${fixed ? `<p class="small muted">Stichwort, Beginn und Ort stammen aus der Einsatzstatistik. Hier trägst du Dauer, Gerät und Drücke ein.</p>` : ""}
    <div class="form-grid">
      <div class="field"><span><label for="agt-kind">Art</label></span>
        <select id="agt-kind" data-agt="kind" ${fixed ? "disabled" : ""}>${Object.entries(kinds).map(([k, label]) =>
          `<option value="${k}" ${d.kind === k ? "selected" : ""}>${esc(label)}</option>`).join("")}</select></div>
      ${agtField("Datum", "date", d.date, { type: "date", attributes: `${lock} required` })}
      ${agtField("Uhrzeit", "time", d.time, { type: "time", attributes: `${lock} required` })}
      ${agtField("Dauer (Minuten)", "duration", d.duration, { type: "number", attributes: 'min="1" max="1440" step="1" required inputmode="numeric"' })}
      ${agtField(d.kind === "uebung" || d.kind === "uebung_einsatz" ? "Thema" : "Einsatzart / Stichwort", "keyword", d.keyword, { attributes: `${lock} maxlength="120"` })}
      ${agtField("Ort (Einsatzstelle, Brandhaus, Übungscontainer)", "place", d.place, { attributes: `${lock && d.id ? "" : lock} maxlength="120"` })}
      ${agtField("Geräteart", "device", d.device, { attributes: 'maxlength="60" list="agt-devices"' })}
      ${fixed ? "" : agtField("Einsatznummer", "reference", d.reference, { attributes: 'maxlength="40"' })}
      ${agtField("Verantwortliche/r", "responsible", d.responsible, { attributes: 'maxlength="80"' })}
      ${agtField("Startdruck (bar, optional)", "startBar", d.startBar, { type: "number", attributes: `min="0" max="${max}" step="1" inputmode="numeric"` })}
      ${agtField("Enddruck (bar, optional)", "endBar", d.endBar, { type: "number", attributes: `min="0" max="${max}" step="1" inputmode="numeric"` })}
      ${hint}
      ${fixed ? "" : `<label class="toggle span-2"><input type="checkbox" data-agt="external" ${d.external ? "checked" : ""}>
        Fremdeintrag (z. B. Werk- oder Berufsfeuerwehr)</label>
        ${d.external ? agtField("Organisation", "organisation", d.organisation, { span: "span-2", attributes: 'maxlength="120" required' }) : ""}`}
      ${lead ? "" : agtField("Notiz", "notes", d.notes, { span: "span-2", attributes: 'maxlength="1000"' })}
    </div>
    <datalist id="agt-devices">${devices.map((x) => `<option value="${esc(x)}">`).join("")}</datalist>
    <div class="form-actions">
      <button type="button" class="btn btn-outline btn-small" data-agt-action="cancel">Abbrechen</button>
      <button type="submit" class="btn btn-primary btn-small">Speichern</button></div></form>`;
}

function agtCandidatesHtml() {
  const rows = agt.candidates.map((c, i) => `<tr><td>${formatDate(c.started_at)}<span class="member-sub">${formatTime(c.started_at)}</span></td>
    <td>${c.source === "incident" ? "Einsatz" : "Übung"}</td><td><b>${esc(c.keyword || "–")}</b></td><td>${esc(c.place || "–")}</td>
    <td class="right">${c.taken ? `<span class="muted">übernommen</span>`
      : `<button type="button" class="btn btn-light btn-small" data-agt-action="take" data-index="${i}">Übernehmen</button>`}</td></tr>`).join("");
  return `<div class="card"><div class="toolbar"><div><h3>Einsätze und Übungen ${agt.data.year}</h3>
      <p class="muted small">Nur Einsätze und Übungen, bei denen du laut Anwesenheit dabei warst.</p></div>
      <button type="button" class="btn btn-outline btn-small" data-agt-action="close-candidates">Schließen</button></div>
    <div class="table-wrap"><table class="mini-table"><thead><tr><th>Datum</th><th>Art</th><th>Stichwort / Thema</th><th>Ort</th><th></th></tr></thead>
    <tbody>${rows || `<tr><td colspan="5" class="muted">Keine Teilnahme in ${agt.data.year} gefunden.</td></tr>`}</tbody></table></div></div>`;
}

/** Stand eines G26.3-Nachweises: PDF der Bescheinigung vorhanden, von der Wehrführung bestätigt? */
function agtMedicalBadge(m) {
  if (!m.has_file) return `<span class="tenant-badge stale" data-tip="Älterer Eintrag ohne PDF der Bescheinigung – bitte neu mit PDF eintragen.">ohne PDF</span>`;
  if (m.confirmed) return `<span class="tenant-badge signed" data-tip="${esc(formatDateTime(m.confirmed.at))}">bestätigt von ${esc(m.confirmed.name)}</span>`;
  return `<span class="tenant-badge stale" data-tip="Die Wehrführung prüft die Bescheinigung und bestätigt sie.">wartet auf Bestätigung</span>`;
}

function agtMedicalFormHtml(attribute) {
  return `<form class="toolbar-inline no-print" ${attribute} novalidate>
      <label class="field"><span>Untersuchung am</span><input type="date" id="agt-examined" required value="${agtToday()}"></label>
      <label class="field"><span>Nächste Prüfung</span><input type="date" id="agt-valid" required></label>
      <label class="field"><span>Bescheinigung (PDF, höchstens 5 MB)</span><input type="file" id="agt-file" accept="application/pdf,.pdf" required></label>
      <button type="submit" class="btn btn-light btn-small">Nachweis eintragen</button></form>`;
}

/** Tabelle der G26.3-Nachweise; `fileUrl(id)` verweist auf das PDF, `actions(m)` liefert Knöpfe (nur am Bildschirm). */
function agtMedicalTable(list, fileUrl, actions) {
  const rows = list.map((m) => `<tr><td>${formatDate(m.examined_on)}</td><td>${formatDate(m.valid_until)}</td>
    <td class="no-print">${m.has_file ? `<a href="${fileUrl(m.id)}" download>PDF laden</a>` : "–"}</td>
    <td>${agtMedicalBadge(m)}${m.entered_by ? ` <span class="muted small">erfasst von ${esc(m.entered_by)}</span>` : ""}</td>
    <td class="right no-print">${actions(m)}</td></tr>`).join("");
  return `<div class="table-wrap"><table class="mini-table"><thead><tr><th>Untersuchung</th><th>Nächste Prüfung</th><th class="no-print">Bescheinigung</th>
    <th>Stand</th><th class="no-print"></th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function agtMedicalHtml() {
  const d = agt.data, current = d.medical[0];
  const history = d.medical.length ? agtMedicalTable(d.medical, (id) => `/api/atemschutz/me/medical/${id}/file`, (m) =>
    `<button type="button" class="btn btn-outline btn-small" data-agt-action="delete-medical" data-id="${m.id}">Löschen</button>`) : "";
  const reminders = d.mail ? `<fieldset class="agt-reminder no-print"><legend class="small"><b>Erinnerung per E-Mail</b> an deine hinterlegte Adresse</legend>
      ${d.reminder_days.map((days) => `<label class="toggle"><input type="checkbox" data-agt-reminder="${days}" ${d.reminder.includes(days) ? "checked" : ""}>
        ${days === 60 ? "2 Monate" : days === 30 ? "1 Monat" : "2 Wochen"} vor Ablauf</label>`).join(" ")}</fieldset>`
    : `<p class="small muted no-print">E-Mail-Erinnerungen sind auf diesem Server nicht eingerichtet.</p>`;
  return `<div class="card"><div class="toolbar"><div><h3>G26.3 (Atemschutz-Untersuchung)</h3>
      <p>Gültig bis: ${agtValidity(current?.valid_until)} ${current ? agtMedicalBadge(current) : ""}</p></div></div>
    <p class="small muted no-print">Ein Nachweis braucht das PDF der ärztlichen Bescheinigung. Es sehen nur du und die Wehrführung, die den Nachweis prüft und bestätigt (jeder Abruf der Wehrführung wird protokolliert).</p>
    ${agtMedicalFormHtml("data-agt-medical")}
    ${reminders}${history}</div>`;
}

/** Stand der Abzeichnung durch die Wehrführung: mit Namen und Datum; nach einer Änderung „veraltet“. */
function agtCosignBadge(c) {
  if (!c) return `<span class="muted small">–</span>`;
  return c.valid ? `<span class="tenant-badge signed" data-tip="${esc(formatDateTime(c.at))}">${esc(c.name)}</span>`
    : `<span class="tenant-badge stale" data-tip="Abgezeichnet von ${esc(c.name)} am ${formatDate(c.at)}, danach wurde der Eintrag geändert.">veraltet</span>`;
}

/** Zellen einer Zeile wie im Atemschutz-Nachweis: Datum, Art, Einsatznummer, Stichwort/Ort, Gerät, Dauer, Verantwortliche/r. */
function agtEntryCells(e, kinds) {
  const by = e.entered_by ? `<br><span class="muted small">erfasst von ${esc(e.entered_by)}</span>` : "";
  return `<td>${formatDate(e.started_at)}<span class="member-sub">${formatTime(e.started_at)}</span></td>
    <td>${esc(kinds[e.kind])}${e.external ? ` <span class="tenant-badge">${esc(e.organisation)}</span>` : ""}${by}</td>
    <td class="hide-mobile">${esc(e.reference || "–")}</td>
    <td><b>${esc(e.keyword || "–")}</b><br><span class="muted small">${esc(e.place || "")}</span></td>
    <td class="hide-mobile">${esc(e.device || "–")}</td>
    <td class="right">${formatDuration(e.duration_min)}${e.start_bar == null ? "" : `<br><span class="muted small">${e.start_bar} → ${e.end_bar} bar</span>`}</td>
    <td class="hide-mobile">${esc(e.responsible || "–")}</td>
    <td>${agtCosignBadge(e.cosign)}</td>`;
}

const AGT_ENTRY_HEAD = `<th>Datum</th><th>Art</th><th class="hide-mobile">Einsatz-Nr.</th><th>Stichwort / Thema, Ort</th>
  <th class="hide-mobile">Gerät</th><th class="right">Dauer</th><th class="hide-mobile">Verantwortliche/r</th><th>Abgezeichnet</th>`;

/** Pflicht je Jahr: Streckendurchgang und Übung unter Einsatzbedingungen. */
function agtYearlyHtml(totals, kinds, year) {
  const items = ["strecke", "uebung_einsatz"].map((k) => totals[k].count
    ? `<span class="tenant-badge signed">${esc(kinds[k])}: erledigt</span>`
    : `<span class="tenant-badge stale">${esc(kinds[k])}: ${year} noch offen</span>`);
  return `<p class="agt-yearly"><b>Pflicht je Jahr:</b> ${items.join(" ")}</p>`;
}

function agtEntriesHtml() {
  const d = agt.data, kinds = d.kinds;
  const rows = d.entries.map((e) => `<tr>${agtEntryCells(e, kinds)}
    <td class="right no-print"><button type="button" class="btn btn-light btn-small" data-agt-action="edit" data-id="${e.id}">Bearbeiten</button>
      <button type="button" class="btn btn-outline btn-small" data-agt-action="delete" data-id="${e.id}">Löschen</button></td></tr>`).join("");
  return `<div class="card list-card"><div class="table-wrap"><table class="table"><thead><tr>${AGT_ENTRY_HEAD}<th class="no-print"></th></tr></thead>
    <tbody>${rows}</tbody></table></div>
    ${d.entries.length ? "" : `<p class="empty-note">Für ${d.year} ist noch nichts eingetragen.</p>`}</div>`;
}

/** Einsichten durch Superadmins (Support, Prüfung) in die eigenen Daten – für die Person immer sichtbar. */
function agtAdminAccessHtml() {
  const access = agt.data.admin_access || [];
  return `<div class="card"><h3>Einsicht durch die Administration</h3>
    <p class="small muted">Superadmins der Anwendung können deine Einträge in Ausnahmefällen (Support, Prüfung) nur lesend einsehen. Jede Einsicht wird hier vermerkt. Die Wehrführung sieht Summen, alle Einträge (ohne Notizen) und die Bescheinigung der G26.3, zeichnet Einträge ab und kann Einträge für dich erfassen (z. B. wenn du kein Handy dabei hattest) – das steht dann am Eintrag.</p>
    ${access.length ? `<ul class="plain small">${access.map((x) => `<li>${esc(x.at)} · ${esc(x.email)}</li>`).join("")}</ul>` : `<p class="small">Bisher keine Einsicht.</p>`}</div>`;
}

// ------------------------------------------------------------ Atemschutzpass (druckbar, nach dem Vorbild des gedruckten Passes)
const PASS_ROWS = { medical: 8, strecke: 12, operational: 16, other: 6 };

/** Tabelle mit festen leeren Zeilen zum handschriftlichen Ergänzen. */
function passTable(head, rows, minimum) {
  const width = head.length;
  const filled = rows.map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join("")}</tr>`).join("");
  const blank = `<tr>${"<td></td>".repeat(width)}</tr>`.repeat(Math.max(0, minimum - rows.length));
  return `<table class="pass-table"><thead><tr>${head.map((h) => `<th>${h}</th>`).join("")}</tr></thead><tbody>${filled}${blank}</tbody></table>`;
}

function passSigned(e) {
  return e.cosign?.valid ? `${esc(e.cosign.name)}<span class="pass-sub">${formatDate(e.cosign.at)}</span>` : "";
}

function agtPassHtml(p) {
  const [last, first] = p.name.includes(", ") ? p.name.split(", ") : [p.name, ""];
  const by = (...kinds) => p.entries.filter((e) => kinds.includes(e.kind));
  const medical = [...p.medical].sort((a, b) => a.examined_on.localeCompare(b.examined_on)).map((m) => [
    formatDate(m.examined_on), formatDate(m.valid_until), m.has_file ? "liegt vor" : "",
    m.confirmed ? `${esc(m.confirmed.name)}<span class="pass-sub">${formatDate(m.confirmed.at)}</span>` : ""]);
  const strecke = by("strecke").map((e) => [e.started_at.slice(0, 4), formatDate(e.started_at), formatDuration(e.duration_min), passSigned(e)]);
  const operational = by("einsatz", "uebung_einsatz").map((e) => [esc(e.reference || ""), formatDate(e.started_at),
    e.kind === "einsatz" ? esc(e.place || "") : "", e.kind === "uebung_einsatz" ? esc(e.place || "") : "", esc(e.device || ""),
    formatDuration(e.duration_min), esc(e.keyword || ""), esc(e.responsible || ""), passSigned(e)]);
  const other = by("uebung").map((e) => [formatDate(e.started_at), esc(e.keyword || ""), esc(e.place || ""), esc(e.device || ""),
    formatDuration(e.duration_min), esc(e.responsible || ""), passSigned(e)]);
  return `<div class="agt-pass">
    <section class="pass-sheet">
      <table class="pass-form"><tr><td colspan="2"><span>Feuerwehr:</span> ${esc(config.name)}</td></tr>
        <tr><td><span>Name</span> ${esc(last)}</td><td><span>Vorname</span> ${esc(first)}</td></tr>
        <tr><td><span>Geburtsdatum:</span></td><td><span>Stamm-Nr.:</span></td></tr></table>
      <h2 class="pass-title">Atemschutzpass</h2>
      <p class="pass-note">Stand ${formatDate(new Date().toISOString())}. Die Einträge stammen aus der Atemschutz-Dokumentation dieser Anwendung; „Abgezeichnet“ nennt die bestätigende Person der Wehrführung.</p>
    </section>
    <section class="pass-sheet"><h2 class="pass-title">Arbeitsmedizinische Vorsorgeuntersuchungen nach G 26, Gruppe 3</h2>
      ${passTable(["Datum der Untersuchung", "Gültigkeit der Untersuchung<sup>1</sup>", "Bescheinigung (PDF)", "Bestätigung der Wehrführung"], medical, PASS_ROWS.medical)}
      <p class="pass-note"><sup>1</sup> Bis zu diesem Zeitpunkt muss eine erneute Untersuchung nach G 26, Gruppe 3 erbracht werden.</p></section>
    <section class="pass-sheet"><h2 class="pass-title">Nachweis über durchgeführte Atemschutzübungen in der Übungsstrecke</h2>
      ${passTable(["Jahr", "Datum", "Dauer", "Abgezeichnet / Unterschrift"], strecke, PASS_ROWS.strecke)}</section>
    <section class="pass-sheet"><h2 class="pass-title">Nachweis über Atemschutzeinsätze und Übungen unter einsatzmäßigen Bedingungen</h2>
      ${passTable(["Einsatznummer", "Datum", "Einsatz / Einsatzstelle", "Brandhaus / Übungscontainer", "Geräteart", "Einsatzdauer", "Einsatzart<sup>*)</sup>", "Verantwortlicher", "Abgezeichnet"], operational, PASS_ROWS.operational)}
      <p class="pass-note"><sup>*)</sup> z. B. Brand, Technische Hilfeleistung, Strahlenschutz, Gefährliche Güter, Heißausbildung</p></section>
    ${other.length ? `<section class="pass-sheet"><h2 class="pass-title">Weitere Atemschutzübungen</h2>
      ${passTable(["Datum", "Thema", "Ort", "Geräteart", "Dauer", "Verantwortlicher", "Abgezeichnet"], other, PASS_ROWS.other)}</section>` : ""}
  </div>`;
}

function agtPassToolbar(close) {
  return `<div class="card no-print"><div class="toolbar"><div><h3>Atemschutzpass</h3>
      <p class="muted small">Alle Jahre, ohne Notizen und Drücke. „Drucken“ erzeugt den Pass (A4 quer) als Ausdruck oder PDF.</p></div>
      <div><button type="button" class="btn btn-primary btn-small" data-agt-print>Drucken</button>
      <button type="button" class="btn btn-outline btn-small" ${close}>Zurück</button></div></div></div>`;
}

// ------------------------------------------------------------ Eigene Ansicht
function renderAgt() {
  const section = $("#view-atemschutz"), d = agt.data;
  if (!d) { loadAgt().then(() => state.view === "atemschutz" && renderAgt()); return; }
  if (!d.linked) {
    section.innerHTML = `<div class="card">${noticeBox("info", "Deine E-Mail-Adresse ist im Personalstamm dieser Wehr nicht hinterlegt.",
      "Bitte die Wehrführung, sie unter Einstellungen → Personen bei dir einzutragen. Danach siehst du hier deine eigene Atemschutz-Dokumentation.")}</div>`;
    return;
  }
  if (agt.pass) { section.innerHTML = agtPassToolbar("data-agt-action=\"pass-close\"") + agtPassHtml(agt.pass); return; }
  const totals = d.totals;
  const figures = Object.entries(d.kinds).map(([k, label]) => [formatDuration(totals[k].minutes), `${label} (${totals[k].count}×)`]);
  const ctx = { kinds: d.kinds, max: d.bar_max, devices: d.devices || [], lead: null };
  section.innerHTML = `
    <p class="print-only print-stamp">${esc(config.name)} · Atemschutz-Nachweis ${d.year} · ${esc(d.name)} · Stand ${formatDate(new Date().toISOString())}</p>
    <div class="card"><div class="toolbar"><div><h3>${esc(d.name)}</h3>
      <p class="muted small no-print">Diese Einträge sieht nur die Wehrführung außer dir: Summen, alle Einträge (ohne Notizen), die Bescheinigung der G26.3 und das Abzeichnen. Sie kann auch Einträge für dich erfassen; das steht dann am Eintrag. Superadmins können sie in Ausnahmefällen lesend einsehen (siehe unten, jede Einsicht wird vermerkt). Fremdeinträge (Werkfeuerwehr, Berufsfeuerwehr) sind möglich.</p></div>
      ${agtYearSelect(d.years, d.year, "data-agt-year")}</div>
      ${keyFigures(figures)}${agtYearlyHtml(totals, d.kinds, d.year)}
      <div class="form-actions left no-print"><button type="button" class="btn btn-primary btn-small" data-agt-action="new">Neuer Eintrag</button>
        <button type="button" class="btn btn-light btn-small" data-agt-action="candidates">Aus Einsatzstatistik übernehmen</button>
        <button type="button" class="btn btn-light btn-small" data-agt-action="pass">Atemschutzpass</button>
        <button type="button" class="btn btn-light btn-small" data-agt-action="print">Als PDF drucken</button></div></div>
    ${agt.form ? agtFormHtml(agt.form, ctx) : ""}${agt.candidates ? agtCandidatesHtml() : ""}
    ${agtEntriesHtml()}${agtMedicalHtml()}<div class="no-print">${agtAdminAccessHtml()}</div>`;
}

async function agtReload() { await loadAgt(); if (state.view === "atemschutz") renderAgt(); }

async function agtRun(action, message) {
  try {
    await action();
    if (message) toast(message);
  } catch (err) { toast(err.message); }
}

async function agtSave() {
  const d = agt.form;
  await agtRun(async () => {
    const url = "/api/atemschutz/me/entries" + (d.id ? `/${d.id}` : "");
    await apiJson(url, d.id ? "PUT" : "POST", agtPayload(d));
    agt.form = null; agt.candidates = null;
    await agtReload();
  }, "Gespeichert.");
}

/** Das PDF der Bescheinigung samt Daten als Formular senden (Server prüft Dateityp und Größe). */
async function agtMedicalPost(url) {
  const file = $("#agt-file").files?.[0];
  if (!file) throw new Error("Bitte die Bescheinigung als PDF anhängen.");
  const form = new FormData();
  form.append("examined_on", $("#agt-examined").value);
  form.append("valid_until", $("#agt-valid").value);
  form.append("file", file);
  return api(url, { method: "POST", body: form });
}

async function agtClick(e) {
  const reminder = e.target.closest("[data-agt-reminder]");
  if (reminder) return;                                                   // wirkt über das change-Ereignis
  if (e.target.closest("[data-agt-print]")) { window.print(); return; }
  const button = e.target.closest("[data-agt-action]");
  if (!button) return;
  const id = Number(button.dataset.id);
  switch (button.dataset.agtAction) {
    case "new": agt.form = emptyAgtDraft(); renderAgt(); $("#agt-kind")?.focus(); break;
    case "print": window.print(); break;
    case "pass":
      await agtRun(async () => { agt.pass = await api("/api/atemschutz/me/pass"); renderAgt(); window.scrollTo(0, 0); });
      break;
    case "pass-close": agt.pass = null; renderAgt(); break;
    case "cancel": agt.form = null; renderAgt(); break;
    case "edit": agt.form = agtDraftFrom(agt.data.entries.find((x) => x.id === id)); renderAgt(); $("#agt-duration")?.focus(); break;
    case "candidates":
      await agtRun(async () => {
        agt.candidates = (await api(`/api/atemschutz/me/candidates?year=${agt.data.year}`)).candidates;
        renderAgt();
      });
      break;
    case "close-candidates": agt.candidates = null; renderAgt(); break;
    case "take": {
      const c = agt.candidates[Number(button.dataset.index)];
      const minutes = c.ended_at ? Math.round((new Date(c.ended_at) - new Date(c.started_at)) / 60000) : "";
      agt.form = { ...emptyAgtDraft(c.source === "incident" ? "einsatz" : "uebung"), source: { kind: c.source, id: c.id },
        date: c.started_at.slice(0, 10), time: formatTime(c.started_at), duration: minutes > 0 ? String(minutes) : "",
        keyword: c.keyword || "", place: c.place || "", locked: true };
      agt.candidates = null; renderAgt(); $("#agt-duration")?.focus();
      break;
    }
    case "delete": {
      const entry = agt.data.entries.find((x) => x.id === id);
      if (!confirm("Diesen Eintrag löschen?")) break;
      await agtRun(async () => { await api(`/api/atemschutz/me/entries/${id}?revision=${entry.revision}`, { method: "DELETE" }); await agtReload(); }, "Eintrag gelöscht.");
      break;
    }
    case "delete-medical":
      if (!confirm("Diesen Nachweis samt PDF löschen?")) break;
      await agtRun(async () => { await api(`/api/atemschutz/me/medical/${id}`, { method: "DELETE" }); await agtReload(); }, "Nachweis gelöscht.");
      break;
  }
}

/** Neu zeichnen, wo das Formular gerade steht (eigene Ansicht oder Einzelansicht der Wehrführung). */
function agtRenderForm() {
  if (agt.form?.lead != null) renderAgtEval(); else renderAgt();
}

function agtInput(e) {
  const field = e.target.dataset?.agt;
  if (!field || !agt.form) return;
  const d = agt.form;
  const map = { startBar: "startBar", endBar: "endBar" };
  if (e.target.type === "checkbox") { d[field] = e.target.checked; agtRenderForm(); $(`#agt-${field}`)?.focus(); return; }
  d[map[field] || field] = e.target.value;
  if (field === "kind") agtRenderForm();
}

async function agtSubmit(e) {
  if (e.target.matches("[data-agt-form]")) { e.preventDefault(); await agtSave(); }
  if (e.target.matches("[data-agt-medical]")) {
    e.preventDefault();
    await agtRun(async () => {
      await agtMedicalPost("/api/atemschutz/me/medical");
      await agtReload();
    }, "Nachweis eingetragen. Er gilt, sobald die Wehrführung ihn bestätigt hat.");
  }
}

async function agtChange(e) {
  if (e.target.matches("[data-agt-year]")) {
    agt.year = Number(e.target.value); agt.form = agt.candidates = null;
    await agtRun(agtReload);
  }
  if (e.target.matches("[data-agt-reminder]")) {
    const offsets = [...$$("[data-agt-reminder]")].filter((x) => x.checked).map((x) => Number(x.dataset.agtReminder));
    await agtRun(async () => {
      agt.data.reminder = (await apiJson("/api/atemschutz/me/reminder", "PUT", { offsets })).reminder;
    }, "Erinnerung gespeichert.");
    renderAgt();
  }
}

// ------------------------------------------------------------ Abzeichnen durch die Wehrführung
function renderAgtCosign() {
  const section = $("#view-agt_cosign"), c = agt.cosign;
  if (!c) { loadAgtCosign().then(() => state.view === "agt_cosign" && renderAgtCosign()); return; }
  const shown = agt.cosignOpen ? c.entries : c.entries.filter((e) => !e.cosign?.valid);
  const rows = shown.map((e) => `<tr><td><b>${esc(e.person)}</b></td>
    <td>${formatDate(e.started_at)}<span class="member-sub">${formatTime(e.started_at)}</span></td>
    <td>${esc(c.kinds[e.kind])}${e.external ? ` <span class="tenant-badge">${esc(e.organisation)}</span>` : ""}</td>
    <td>${esc(e.keyword || "–")}<span class="member-sub">${esc(e.place || "")}</span></td>
    <td class="right">${formatDuration(e.duration_min)}</td>
    <td class="right hide-mobile">${e.start_bar == null ? "–" : `${e.start_bar} → ${e.end_bar} bar`}</td>
    <td>${agtCosignBadge(e.cosign)}</td>
    <td class="right">${e.cosign?.valid
      ? `<button type="button" class="btn btn-outline btn-small" data-agt-cosign="withdraw" data-id="${e.id}">Zurücknehmen</button>`
      : `<button type="button" class="btn btn-light btn-small" data-agt-cosign="sign" data-id="${e.id}" data-revision="${e.revision}">${e.cosign ? "Erneut abzeichnen" : "Abzeichnen"}</button>`}</td></tr>`).join("");
  section.innerHTML = `<div class="card list-card"><div class="toolbar"><div><h3>Einträge abzeichnen ${c.year}</h3>
      <p class="muted small">Du bestätigst einen Eintrag mit deinem Namen; die Person sieht, wer abgezeichnet hat. Ändert sie den Eintrag danach, gilt die Abzeichnung als veraltet. Notizen siehst du nicht, jeder Abruf und jede Abzeichnung wird protokolliert. Eigene Einträge zeichnest du nicht selbst ab.</p></div>
      ${agtYearSelect(c.years, c.year, "data-agt-cosign-year")}</div>
    <label class="toggle"><input type="checkbox" data-agt-cosign-all ${agt.cosignOpen ? "checked" : ""}> auch bereits abgezeichnete zeigen</label>
    <div class="table-wrap"><table class="table"><thead><tr><th>Person</th><th>Datum</th><th>Art</th><th>Stichwort / Ort</th><th class="right">Dauer</th>
      <th class="right hide-mobile">Druck</th><th>Abgezeichnet</th><th></th></tr></thead><tbody>${rows}</tbody></table></div>
    ${shown.length ? "" : `<p class="empty-note">Nichts zum Abzeichnen in ${c.year}.</p>`}</div>`;
}

async function agtCosignClick(e) {
  const button = e.target.closest("[data-agt-cosign]");
  if (!button) return;
  const id = Number(button.dataset.id), sign = button.dataset.agtCosign === "sign";
  await agtRun(async () => {
    if (sign) await apiJson(`/api/atemschutz/cosign/${id}`, "POST", { revision: Number(button.dataset.revision) });
    else await api(`/api/atemschutz/cosign/${id}`, { method: "DELETE" });
    await loadAgtCosign(); renderAgtCosign();
  }, sign ? "Abgezeichnet." : "Abzeichnung zurückgenommen.");
}

// ------------------------------------------------------------ Auswertung der Wehrführung
/** Erfassen für die angezeigte Person: Basis aller Aufrufe der Einzelansicht. */
const agtPersonUrl = (suffix = "") => `/api/atemschutz/people/${agt.person.id}${suffix}`;

/** Einzelansicht einer Person (Wehrführung hält nach und erfasst bei Bedarf): alle Einträge des Jahres und G26.3, druckbar. */
function agtPersonHtml() {
  const p = agt.person, kinds = agt.summary.kinds;
  const rows = p.entries.map((e) => `<tr>${agtEntryCells(e, kinds)}
    <td class="right no-print"><button type="button" class="btn btn-light btn-small" data-agt-lead="edit" data-id="${e.id}">Bearbeiten</button>
      <button type="button" class="btn btn-outline btn-small" data-agt-lead="delete" data-id="${e.id}">Löschen</button></td></tr>`).join("");
  const medical = p.medical.length ? agtMedicalTable(p.medical, (id) => agtPersonUrl(`/medical/${id}/file`), (m) =>
    `${m.has_file && !m.confirmed ? `<button type="button" class="btn btn-light btn-small" data-agt-lead="confirm" data-id="${m.id}">Bestätigen</button>` : ""}
     ${m.confirmed ? `<button type="button" class="btn btn-outline btn-small" data-agt-lead="unconfirm" data-id="${m.id}">Bestätigung zurücknehmen</button>` : ""}
     <button type="button" class="btn btn-outline btn-small" data-agt-lead="delete-medical" data-id="${m.id}">Löschen</button>`) : "";
  const figures = Object.entries(kinds).map(([k, label]) => [formatDuration(p.totals[k].minutes), `${label} (${p.totals[k].count}×)`]);
  const ctx = { kinds, max: 400, devices: agt.summary.devices || [], lead: p.name };
  return `<p class="print-only print-stamp">${esc(config.name)} · Atemschutz-Nachweis ${p.year} · ${esc(p.name)} · Stand ${formatDate(new Date().toISOString())}</p>
    <div class="card"><div class="toolbar"><div><h3>${esc(p.name)} ${p.year}</h3>
      <p>G26.3 gültig bis: ${agtValidity(p.medical[0]?.valid_until)} ${p.medical[0] ? agtMedicalBadge(p.medical[0]) : ""}</p></div>
      <div class="no-print"><button type="button" class="btn btn-light btn-small" data-agt-lead="pass">Atemschutzpass</button>
      <button type="button" class="btn btn-light btn-small" data-agt-print>Als PDF drucken</button>
      <button type="button" class="btn btn-outline btn-small" data-agt-person-close>Schließen</button></div></div>
      ${keyFigures(figures)}${agtYearlyHtml(p.totals, kinds, p.year)}
      <div class="form-actions left no-print"><button type="button" class="btn btn-primary btn-small" data-agt-lead="new">Eintrag erfassen</button>
        <button type="button" class="btn btn-light btn-small" data-agt-lead="medical-form">G26.3-Nachweis eintragen</button></div>
      <p class="small muted no-print">Du erfasst im Namen von ${esc(p.name)} (z. B. wenn kein Handy dabei war). Das steht am Eintrag und im Protokoll; Notizen der Person siehst du nicht.</p></div>
    ${agt.form?.lead != null ? agtFormHtml(agt.form, ctx) : ""}
    ${agt.leadMedical ? `<div class="card no-print"><h3>G26.3-Nachweis für ${esc(p.name)}</h3>
      <p class="small muted">Mit dem PDF der Bescheinigung. Von dir erfasste Nachweise gelten als von dir bestätigt.</p>${agtMedicalFormHtml("data-agt-lead-medical")}</div>` : ""}
    <div class="card"><div class="table-wrap"><table class="table"><thead><tr>${AGT_ENTRY_HEAD}<th class="no-print"></th></tr></thead><tbody>${rows}</tbody></table></div>
      ${p.entries.length ? "" : `<p class="empty-note">Für ${p.year} sind keine Einträge vorhanden.</p>`}</div>
    <div class="card"><h4>G26.3 (Atemschutz-Untersuchung)</h4>${medical || `<p class="small muted">Noch kein Nachweis eingetragen.</p>`}</div>`;
}

/** Klartext zur G26.3 in der Übersicht: gültig bis + Prüfstand. */
function agtMedicalCell(p) {
  if (!p.valid_until) return agtValidity(null);
  const state = !p.has_file ? `<span class="tenant-badge stale">ohne PDF</span>`
    : p.confirmed ? "" : `<span class="tenant-badge stale">prüfen</span>`;
  return `${agtValidity(p.valid_until)} ${state}`;
}

function agtRequirementFigures(s) {
  return keyFigures(s.yearly.map((k) => [`${s.requirements[k].done} von ${s.requirements[k].of}`, s.kinds[k]]));
}

function renderAgtEval() {
  const section = $("#view-agt_eval"), s = agt.summary;
  if (!s) { loadAgtSummary().then(() => state.view === "agt_eval" && renderAgtEval()); return; }
  if (agt.leadPass) { section.innerHTML = agtPassToolbar("data-agt-pass-close") + agtPassHtml(agt.leadPass); return; }
  const cell = (p, k) => {
    const x = p.kinds[k];
    if (x.count) return `<td class="right">${formatDuration(x.minutes)} <span class="member-sub">${x.count}×</span></td>`;
    return `<td class="right">${p.carrier && s.yearly.includes(k) ? `<span class="warn-text">fehlt</span>` : "–"}</td>`;
  };
  const open = (p) => p.carrier && s.yearly.some((k) => !p.kinds[k].count);
  const shown = agt.openOnly ? s.people.filter(open) : s.people;
  const rows = shown.map((p) => `<tr><td><button type="button" class="link-button" data-agt-person="${p.id}"><b>${esc(p.name)}</b></button>${p.linked ? "" : ` <span class="tenant-badge">ohne E-Mail</span>`}</td>
    ${Object.keys(s.kinds).map((k) => cell(p, k)).join("")}
    <td class="right"><b>${formatDuration(p.minutes)}</b></td><td class="right">${agtMedicalCell(p)}</td></tr>`).join("");
  section.innerHTML = `${agt.person ? agtPersonHtml() : ""}<p class="print-only print-stamp ${agt.person ? "no-print" : ""}">${esc(config.name)} · Atemschutz-Auswertung ${s.year} · Stand ${formatDate(new Date().toISOString())}</p>
    <div class="card list-card ${agt.person ? "no-print" : ""}"><div class="toolbar"><div><h3>Atemschutz je Person ${s.year}</h3>
      <p class="muted small no-print">Summen und das Ablaufdatum der G26.3 je Person. Pflicht je Jahr sind der Streckendurchgang und eine Übung unter Einsatzbedingungen; „fehlt“ steht bei Geräteträgern (Eintrag im Jahr oder gültige G26.3) ohne diesen Eintrag. Ein Klick auf den Namen zeigt alle Einträge und G26.3-Nachweise (ohne Notizen; jeder Abruf wird protokolliert) und erlaubt das Erfassen für die Person. Zeiten sind die eingetragenen Dauern.</p></div>
      ${agtYearSelect(s.years, s.year, "data-agt-summary-year")}
      <button type="button" class="btn btn-light btn-small no-print" data-agt-print>Als PDF drucken</button></div>
    ${agtRequirementFigures(s)}
    <label class="toggle no-print"><input type="checkbox" data-agt-open-only ${agt.openOnly ? "checked" : ""}> nur Personen mit offener Pflichtübung zeigen</label>
    <div class="table-wrap"><table class="table"><thead><tr><th>Person</th>${Object.values(s.kinds).map((l) => `<th class="right">${esc(l)}</th>`).join("")}
      <th class="right">Gesamt</th><th class="right">G26.3 gültig bis</th></tr></thead><tbody>${rows}</tbody></table></div>
    ${shown.length ? "" : `<p class="empty-note">${s.people.length ? "Niemand hat offene Pflichtübungen." : "Keine aktiven Personen im Personalstamm."}</p>`}</div>`;
}

// ------------------------------------------------------------ Formblatt (Wehrführung): ein Eintrag für mehrere Personen
function renderAgtSheet() {
  const section = $("#view-agt_sheet"), s = agt.summary, d = agt.sheet;
  if (!s || !d) { loadAgtSheet().then(() => state.view === "agt_sheet" && renderAgtSheet()); return; }
  const chosen = new Set(d.members), needle = agt.sheetFilter.trim().toLowerCase();
  const people = s.people.filter((p) => !needle || p.name.toLowerCase().includes(needle));
  const list = people.map((p) => {
    const expired = p.valid_until && agtDaysLeft(p.valid_until) < 0;
    return `<label class="toggle agt-person"><input type="checkbox" data-agt-sheet-person="${p.id}" ${chosen.has(p.id) ? "checked" : ""}>
      ${esc(p.name)}${!p.valid_until ? ` <span class="tenant-badge stale">keine G26.3</span>` : expired ? ` <span class="tenant-badge stale">G26.3 abgelaufen</span>` : ""}</label>`;
  }).join("");
  const field = (label, name, value, { type = "text", attributes = "", span = "" } = {}) => `<div class="field ${span}"><span><label for="agt-sheet-${name}">${label}</label></span>
    <input id="agt-sheet-${name}" data-agt-sheet="${name}" type="${type}" value="${esc(value)}" ${attributes}></div>`;
  section.innerHTML = `<form class="card" data-agt-sheet-form novalidate><h3>Formblatt Atemschutzübung</h3>
    <p class="muted small">Eine Übung (oder ein Einsatz) einmal erfassen und die Teilnehmenden ankreuzen – für jede Person entsteht derselbe Eintrag in ihrer Dokumentation. Wer den Eintrag schon hat, wird übersprungen. Das steht an den Einträgen („erfasst von“) und im Protokoll.</p>
    <div class="form-grid">
      <div class="field"><span><label for="agt-sheet-kind">Art</label></span><select id="agt-sheet-kind" data-agt-sheet="kind">${Object.entries(s.kinds).map(([k, label]) =>
        `<option value="${k}" ${d.kind === k ? "selected" : ""}>${esc(label)}</option>`).join("")}</select></div>
      ${field("Datum", "date", d.date, { type: "date", attributes: "required" })}
      ${field("Uhrzeit", "time", d.time, { type: "time", attributes: "required" })}
      ${field("Dauer (Minuten)", "duration", d.duration, { type: "number", attributes: 'min="1" max="1440" step="1" required inputmode="numeric"' })}
      ${field("Thema / Einsatzart", "keyword", d.keyword, { attributes: 'maxlength="120"' })}
      ${field("Ort (Brandhaus, Übungscontainer, Strecke)", "place", d.place, { attributes: 'maxlength="120"' })}
      ${field("Geräteart", "device", d.device, { attributes: 'maxlength="60" list="agt-sheet-devices"' })}
      ${field("Verantwortliche/r", "responsible", d.responsible, { attributes: 'maxlength="80"' })}
      <label class="toggle span-2"><input type="checkbox" data-agt-sheet="sign" ${d.sign ? "checked" : ""}> gleich mit meinem Namen abzeichnen (nicht bei meinem eigenen Eintrag)</label>
    </div>
    <datalist id="agt-sheet-devices">${(s.devices || []).map((x) => `<option value="${esc(x)}">`).join("")}</datalist>
    <h4>Teilnehmende (${d.members.length} gewählt)</h4>
    <div class="toolbar-inline"><label class="field"><span>Suchen</span><input type="search" data-agt-sheet-filter value="${esc(agt.sheetFilter)}" autocomplete="off"></label>
      <button type="button" class="btn btn-outline btn-small" data-agt-sheet-all="1">Alle angezeigten wählen</button>
      <button type="button" class="btn btn-outline btn-small" data-agt-sheet-all="0">Auswahl leeren</button></div>
    <div class="agt-people">${list || `<p class="muted small">Keine Person gefunden.</p>`}</div>
    <div class="form-actions"><button type="submit" class="btn btn-primary btn-small" ${d.members.length ? "" : "disabled"}>Für ${plural(d.members.length, "Person", "Personen")} eintragen</button></div></form>`;
}

function agtSheetInput(e) {
  const d = agt.sheet;
  if (!d) return;
  if (e.target.matches("[data-agt-sheet-filter]")) {
    agt.sheetFilter = e.target.value; renderAgtSheet();
    const box = $("[data-agt-sheet-filter]");
    box?.focus(); box?.setSelectionRange?.(box.value.length, box.value.length);
    return;
  }
  const person = e.target.dataset?.agtSheetPerson;
  if (person) {
    const id = Number(person);
    d.members = e.target.checked ? [...new Set([...d.members, id])] : d.members.filter((x) => x !== id);
    renderAgtSheet();
    return;
  }
  const field = e.target.dataset?.agtSheet;
  if (!field) return;
  d[field] = e.target.type === "checkbox" ? e.target.checked : e.target.value;
  if (field === "kind" || field === "sign") renderAgtSheet();
}

async function agtSheetClick(e) {
  const all = e.target.closest("[data-agt-sheet-all]");
  if (!all || !agt.sheet) return;
  const needle = agt.sheetFilter.trim().toLowerCase();
  const ids = agt.summary.people.filter((p) => !needle || p.name.toLowerCase().includes(needle)).map((p) => p.id);
  agt.sheet.members = all.dataset.agtSheetAll === "1" ? [...new Set([...agt.sheet.members, ...ids])] : [];
  renderAgtSheet();
}

async function agtSheetSubmit(e) {
  e.preventDefault();
  await agtRun(async () => {
    const result = await apiJson("/api/atemschutz/exercise", "POST", agtSheetPayload(agt.sheet));
    const skipped = result.skipped.length ? `, ${plural(result.skipped.length, "Person", "Personen")} übersprungen (Eintrag schon vorhanden)` : "";
    agt.sheet = { ...emptyAgtSheet(), kind: agt.sheet.kind, place: agt.sheet.place, device: agt.sheet.device, responsible: agt.sheet.responsible };
    agt.summary = agt.cosign = null;
    await loadAgtSheet();
    renderAgtSheet();
    toast(`${plural(result.created.length, "Eintrag", "Einträge")} angelegt${skipped}.`, { duration: 6000 });
  });
}

// ------------------------------------------------------------ Handlungen der Wehrführung in der Einzelansicht
async function agtLeadRefresh() {
  const year = agt.summary.year, id = agt.person.id;
  await loadAgtSummary();
  agt.person = await api(`/api/atemschutz/people/${id}?year=${year}`);
  agt.cosign = null;
  renderAgtEval();
}

async function agtLeadClick(e) {
  const button = e.target.closest("[data-agt-lead]");
  if (!button || !agt.person) return;
  const id = Number(button.dataset.id), kind = button.dataset.agtLead;
  switch (kind) {
    case "new":
      agt.form = { ...emptyAgtDraft("uebung_einsatz"), lead: agt.person.id, date: agt.person.year === agtThisYear() ? agtToday() : `${agt.person.year}-06-01` };
      renderAgtEval(); $("#agt-duration")?.focus();
      break;
    case "edit": agt.form = { ...agtDraftFrom(agt.person.entries.find((x) => x.id === id)), lead: agt.person.id }; renderAgtEval(); $("#agt-duration")?.focus(); break;
    case "cancel": agt.form = null; renderAgtEval(); break;
    case "delete": {
      const entry = agt.person.entries.find((x) => x.id === id);
      if (!confirm(`Diesen Eintrag von ${agt.person.name} löschen?`)) break;
      await agtRun(async () => { await api(agtPersonUrl(`/entries/${id}?revision=${entry.revision}`), { method: "DELETE" }); await agtLeadRefresh(); }, "Eintrag gelöscht.");
      break;
    }
    case "medical-form": agt.leadMedical = !agt.leadMedical; renderAgtEval(); break;
    case "confirm":
      await agtRun(async () => { await api(agtPersonUrl(`/medical/${id}/confirm`), { method: "POST" }); await agtLeadRefresh(); }, "Nachweis bestätigt.");
      break;
    case "unconfirm":
      await agtRun(async () => { await api(agtPersonUrl(`/medical/${id}/confirm`), { method: "DELETE" }); await agtLeadRefresh(); }, "Bestätigung zurückgenommen.");
      break;
    case "delete-medical":
      if (!confirm("Diesen Nachweis samt PDF löschen?")) break;
      await agtRun(async () => { await api(agtPersonUrl(`/medical/${id}`), { method: "DELETE" }); await agtLeadRefresh(); }, "Nachweis gelöscht.");
      break;
    case "pass":
      await agtRun(async () => { agt.leadPass = await api(agtPersonUrl("/pass")); renderAgtEval(); window.scrollTo(0, 0); });
      break;
  }
}

async function agtLeadSubmit(e) {
  if (e.target.matches("[data-agt-form]") && agt.form?.lead != null) {
    e.preventDefault();
    const d = agt.form;
    await agtRun(async () => {
      await apiJson(agtPersonUrl(`/entries${d.id ? `/${d.id}` : ""}`), d.id ? "PUT" : "POST", agtPayload(d));
      agt.form = null;
      await agtLeadRefresh();
    }, "Gespeichert.");
  }
  if (e.target.matches("[data-agt-lead-medical]")) {
    e.preventDefault();
    await agtRun(async () => {
      await agtMedicalPost(agtPersonUrl("/medical"));
      agt.leadMedical = false;
      await agtLeadRefresh();
    }, "Nachweis eingetragen und bestätigt.");
  }
}

VIEWS.atemschutz = { label: "Atemschutz", sub: "Meine Einträge", title: "Atemschutz", noYear: true, load: loadAgt, render: renderAgt,
  permission: "agt.own", single: true, help: "sec_atemschutz" };
VIEWS.agt_eval = { label: "Atemschutz", sub: "Auswertung", title: "Atemschutz-Auswertung", noYear: true, load: loadAgtSummary,
  render: renderAgtEval, permission: "agt.evaluate", single: true, help: "sec_atemschutz" };

VIEWS.agt_cosign = { label: "Atemschutz", sub: "Abzeichnen", title: "Atemschutz-Einträge abzeichnen", noYear: true,
  load: loadAgtCosign, render: renderAgtCosign, permission: "agt.evaluate", single: true, help: "agt_cosign" };
VIEWS.agt_sheet = { label: "Atemschutz", sub: "Formblatt", title: "Formblatt Atemschutzübung", noYear: true,
  load: loadAgtSheet, render: renderAgtSheet, permission: "agt.evaluate", single: true, help: "agt_sheet" };

const agtView = $("#view-atemschutz");
agtView.addEventListener("click", agtClick);
agtView.addEventListener("input", agtInput);
agtView.addEventListener("change", agtChange);
agtView.addEventListener("submit", agtSubmit);
$("#view-agt_eval").addEventListener("click", async (e) => {
  if (e.target.closest("[data-agt-print]")) { window.print(); return; }
  if (e.target.closest("[data-agt-pass-close]")) { agt.leadPass = null; renderAgtEval(); return; }
  if (e.target.closest("[data-agt-person-close]")) { agt.person = null; agt.form = null; agt.leadMedical = false; renderAgtEval(); return; }
  if (e.target.closest("[data-agt-action=cancel]") && agt.form?.lead != null) { agt.form = null; renderAgtEval(); return; }
  if (e.target.closest("[data-agt-lead]")) { await agtLeadClick(e); return; }
  const open = e.target.closest("[data-agt-person]");
  if (!open) return;
  await agtRun(async () => {
    agt.form = null; agt.leadMedical = false; agt.leadPass = null;
    agt.person = await api(`/api/atemschutz/people/${open.dataset.agtPerson}?year=${agt.summary.year}`);
    renderAgtEval(); window.scrollTo(0, 0);
  });
});
$("#view-agt_eval").addEventListener("input", agtInput);
$("#view-agt_eval").addEventListener("submit", agtLeadSubmit);
$("#view-agt_eval").addEventListener("change", async (e) => {
  if (e.target.matches("[data-agt-open-only]")) { agt.openOnly = e.target.checked; renderAgtEval(); return; }
  if (!e.target.matches("[data-agt-summary-year]")) return;
  agt.summaryYear = Number(e.target.value); agt.person = agt.leadPass = agt.form = null;
  await agtRun(async () => { await loadAgtSummary(); renderAgtEval(); });
});
$("#view-agt_cosign").addEventListener("click", agtCosignClick);
$("#view-agt_cosign").addEventListener("change", async (e) => {
  if (e.target.matches("[data-agt-cosign-all]")) { agt.cosignOpen = e.target.checked; renderAgtCosign(); return; }
  if (!e.target.matches("[data-agt-cosign-year]")) return;
  agt.cosignYear = Number(e.target.value);
  await agtRun(async () => { await loadAgtCosign(); renderAgtCosign(); });
});
$("#view-agt_sheet").addEventListener("input", agtSheetInput);
$("#view-agt_sheet").addEventListener("click", agtSheetClick);
$("#view-agt_sheet").addEventListener("submit", agtSheetSubmit);
