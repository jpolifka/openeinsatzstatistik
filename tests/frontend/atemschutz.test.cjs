// Atemschutz-Dokumentation (static/atemschutz.js): Ansichten, Nutzlast ohne Personen-ID, Darstellung ohne Einzelheiten Dritter.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

function load(extra = {}) {
  const els = {};
  const el = (key) => (els[key] ||= { innerHTML: "", value: "", addEventListener() {}, focus() {}, hidden: false });
  const context = vm.createContext({
    VIEWS: {}, document: { addEventListener() {} }, state: { year: 2026, view: "atemschutz" }, config: { scope: "t:a", permissions: ["agt.own"] },
    $: el, $$: () => [], esc: (s) => String(s ?? ""), plural: (n, one, many) => `${n} ${n === 1 ? one : many}`,
    formatDuration: (m) => `${m} min`, formatDate: (i) => i, formatDateTime: (i) => i, formatTime: (i) => i.slice(11, 16), keyFigures: (e) => e.map(([v, l]) => `${v} ${l}`).join(","),
    noticeBox: (kind, title) => `[${kind}] ${title}`, toast() {}, api: async () => ({}), apiJson: async () => ({}), ...extra,
  });
  vm.runInContext(fs.readFileSync("static/atemschutz.js", "utf8"), context);
  return { context, els };
}

test("Zwei Ansichten mit eigenen Rechten, ein Reiter, Bereiche in der Seite", () => {
  const { context } = load();
  assert.equal(context.VIEWS.atemschutz.permission, "agt.own");
  assert.equal(context.VIEWS.agt_eval.permission, "agt.evaluate");
  assert.ok(context.VIEWS.atemschutz.single && context.VIEWS.agt_eval.single);
  const html = fs.readFileSync("static/index.html", "utf8");
  assert.match(html, /id="view-atemschutz"/);
  assert.match(html, /id="view-agt_eval"/);
  assert.match(html, /atemschutz\.js/);
  assert.match(fs.readFileSync("static/app.js", "utf8"), /views: \["atemschutz", "agt_eval", "agt_cosign", "agt_sheet"\]/);
});

test("Die Nutzlast enthält nie eine Personen-ID oder E-Mail", () => {
  const { context } = load();
  const payload = (code) => JSON.stringify(vm.runInContext(code, context));
  const manual = payload(`agtPayload({ id: null, revision: null, kind: "strecke", date: "2026-03-01", time: "19:00", duration: "20",
    place: "Strecke", keyword: "", startBar: "300", endBar: "120", external: false, organisation: "", notes: "", source: null })`);
  assert.doesNotMatch(manual, /member|email/);
  assert.match(manual, /"started_at":"2026-03-01T19:00"/);
  assert.match(manual, /"start_bar":300/);
  const taken = JSON.parse(payload(`agtPayload({ id: null, source: { kind: "incident", id: 7 }, kind: "einsatz", date: "2026-03-01",
    time: "10:00", duration: "45", place: "x", keyword: "y", startBar: "", endBar: "", notes: "n" })`));
  assert.deepEqual(Object.keys(taken).sort(), ["duration_min", "end_bar", "notes", "source", "start_bar"]);   // Stichwort, Beginn, Ort holt der Server
  const external = JSON.parse(payload(`agtPayload({ id: 3, revision: 1, kind: "einsatz", date: "2026-03-01", time: "10:00", duration: "45",
    place: "", keyword: "", startBar: "", endBar: "", external: true, organisation: "Werkfeuerwehr", notes: "", source: null })`));
  assert.equal(external.organisation, "Werkfeuerwehr");
  assert.equal(external.revision, 1);
});

test("Ohne E-Mail im Personalstamm: Hinweis statt Daten", () => {
  const { context, els } = load();
  vm.runInContext(`agt.data = { linked: false }; renderAgt();`, context);
  assert.match(els["#view-atemschutz"].innerHTML, /nicht hinterlegt/);
});

const KINDS = `{ einsatz: "Einsatz", uebung_einsatz: "Übung unter Einsatzbedingungen", uebung: "Übung", strecke: "Streckendurchgang" }`;
const NONE = `{ count: 0, minutes: 0 }`;

test("Auswertung zeigt Summen, den Ablauf der G26.3 und fehlende Pflichtübungen", () => {
  const { context, els } = load();
  vm.runInContext(`agt.summary = { year: 2026, years: [2026], kinds: ${KINDS}, yearly: ["strecke", "uebung_einsatz"], devices: [],
    requirements: { strecke: { done: 1, of: 2 }, uebung_einsatz: { done: 0, of: 2 } },
    people: [{ id: 1, name: "Beispiel, Anna", linked: true, minutes: 80, valid_until: "2099-01-01", has_file: true, confirmed: true, carrier: true,
      kinds: { einsatz: { count: 1, minutes: 60 }, uebung_einsatz: ${NONE}, uebung: ${NONE}, strecke: { count: 1, minutes: 20 } } },
      { id: 2, name: "Muster, Berta", linked: false, minutes: 0, valid_until: null, has_file: false, confirmed: false, carrier: true,
      kinds: { einsatz: ${NONE}, uebung_einsatz: ${NONE}, uebung: ${NONE}, strecke: ${NONE} } },
      { id: 3, name: "Probe, Carl", linked: true, minutes: 0, valid_until: "2099-01-01", has_file: true, confirmed: false, carrier: false,
      kinds: { einsatz: ${NONE}, uebung_einsatz: ${NONE}, uebung: ${NONE}, strecke: ${NONE} } }] };
    renderAgtEval();`, context);
  const html = els["#view-agt_eval"].innerHTML;
  assert.match(html, /Beispiel, Anna/);
  assert.match(html, /60 min/);
  assert.match(html, /ohne E-Mail/);
  assert.match(html, /nicht erfasst/);
  assert.match(html, /1 von 2 Streckendurchgang/);              // Pflicht je Jahr als Kennzahl
  assert.match(html, /0 von 2 Übung unter Einsatzbedingungen/);
  assert.equal((html.match(/warn-text">fehlt/g) || []).length, 3);   // Anna: Übung u. E.; Berta: beide; Carl ist kein Geräteträger
  assert.match(html, /prüfen/);                                      // PDF liegt vor, Bestätigung fehlt (Carl)
  assert.doesNotMatch(html, /\d bar|<th[^>]*>Ort/);
  vm.runInContext("agt.openOnly = true; renderAgtEval();", context);
  const open = els["#view-agt_eval"].innerHTML;
  assert.match(open, /Muster, Berta/);
  assert.doesNotMatch(open, /Probe, Carl/);
});

test("Atemschutzpass: Spalten wie im gedruckten Nachweis, ohne Notizen und Drücke, mit Leerzeilen", () => {
  const { context } = load({ config: { scope: "t:a", name: "FF Altenau" } });
  const html = vm.runInContext(`agtPassHtml({ name: "Beispiel, Anna", kinds: ${KINDS}, entries: [
    { kind: "einsatz", started_at: "2026-03-12T10:00:00", duration_min: 30, place: "Musterweg 1", keyword: "B2", reference: "17/2026",
      device: "Behältergerät", responsible: "M. Muster", cosign: { name: "Willi Wehrführer", at: "2026-03-14 10:00:00", valid: true } },
    { kind: "uebung_einsatz", started_at: "2026-05-02T19:00:00", duration_min: 40, place: "Brandhaus", keyword: "Heißausbildung",
      reference: null, device: null, responsible: null, cosign: null },
    { kind: "strecke", started_at: "2026-04-01T18:00:00", duration_min: 20, place: "Strecke", cosign: null }],
    medical: [{ examined_on: "2025-02-01", valid_until: "2028-02-01", has_file: true, confirmed: { name: "Willi Wehrführer", at: "2025-02-03 09:00:00" } }] })`, context);
  assert.match(html, /Atemschutzpass/);
  assert.match(html, /FF Altenau/);
  assert.match(html, /Arbeitsmedizinische Vorsorgeuntersuchungen nach G 26, Gruppe 3/);
  assert.match(html, /Brandhaus \/ Übungscontainer/);
  assert.match(html, /Einsatz \/ Einsatzstelle/);
  assert.match(html, /<td>17\/2026<\/td>/);
  assert.match(html, /<td>Brandhaus<\/td>/);                          // Übung unter Einsatzbedingungen: Spalte Brandhaus/Übungscontainer
  assert.match(html, /Willi Wehrführer/);
  assert.ok((html.match(/<td><\/td>/g) || []).length > 40);          // Leerzeilen zum Ergänzen von Hand
  assert.doesNotMatch(html, /bar|geheim|Notiz/);
});

test("Wehrführung erfasst ohne Notizen; das Formblatt nennt nur Personen-IDs und keine Adressen", () => {
  const { context } = load();
  const payload = (code) => vm.runInContext(code, context);
  const lead = payload(`agtPayload({ id: null, revision: null, kind: "uebung_einsatz", date: "2026-03-01", time: "19:00", duration: "40",
    place: "Brandhaus", keyword: "", startBar: "", endBar: "", external: false, organisation: "", notes: "geheim", source: null,
    device: "Behältergerät", reference: "", responsible: "M. Muster", lead: 7 })`);
  assert.equal("notes" in lead, false);
  assert.equal(lead.device, "Behältergerät");
  const sheet = payload(`agtSheetPayload({ kind: "uebung_einsatz", date: "2026-03-01", time: "19:00", duration: "40", place: "Brandhaus",
    keyword: "", device: "", responsible: "", sign: true, members: [1, 2] })`);
  assert.deepEqual([...sheet.member_ids], [1, 2]);
  assert.equal(sheet.started_at, "2026-03-01T19:00");
  assert.equal(sheet.sign, true);
  assert.doesNotMatch(JSON.stringify(sheet), /email|@/);
});

test("Formblatt: Teilnehmerliste mit Warnung bei fehlender oder abgelaufener G26.3", () => {
  const { context, els } = load();
  vm.runInContext(`agt.summary = { year: 2026, kinds: ${KINDS}, devices: ["Behältergerät"], yearly: [], requirements: {},
    people: [{ id: 1, name: "Beispiel, Anna", valid_until: "2099-01-01" }, { id: 2, name: "Muster, Berta", valid_until: "2020-01-01" },
      { id: 3, name: "Probe, Carl", valid_until: null }] };
    agt.sheet = emptyAgtSheet(); agt.sheet.members = [1]; renderAgtSheet();`, context);
  const html = els["#view-agt_sheet"].innerHTML;
  assert.match(html, /Für 1 Person eintragen/);
  assert.match(html, /data-agt-sheet-person="1" checked/);
  assert.match(html, /G26.3 abgelaufen/);
  assert.match(html, /keine G26.3/);
  vm.runInContext(`agt.sheetFilter = "probe"; renderAgtSheet();`, context);
  assert.doesNotMatch(els["#view-agt_sheet"].innerHTML, /Beispiel, Anna/);
});

test("Eigene Ansicht: Pflicht je Jahr, G26.3 nur mit PDF-Feld und Status", () => {
  const { context, els } = load();
  vm.runInContext(`agt.data = { linked: true, year: 2026, years: [2026], name: "Beispiel, Anna", kinds: ${KINDS}, bar_max: 400, devices: [], reminder: [],
    reminder_days: [60, 30, 14], mail: false, admin_access: [], entries: [],
    totals: { einsatz: ${NONE}, uebung_einsatz: ${NONE}, uebung: ${NONE}, strecke: { count: 1, minutes: 20 } },
    medical: [{ id: 5, examined_on: "2025-02-01", valid_until: "2028-02-01", has_file: true, confirmed: null, entered_by: null },
              { id: 4, examined_on: "2020-02-01", valid_until: "2023-02-01", has_file: false, confirmed: null, entered_by: null }] };
    renderAgt();`, context);
  const html = els["#view-atemschutz"].innerHTML;
  assert.match(html, /Streckendurchgang: erledigt/);
  assert.match(html, /Übung unter Einsatzbedingungen: 2026 noch offen/);
  assert.match(html, /type="file" id="agt-file" accept="application\/pdf,\.pdf" required/);
  assert.match(html, /\/api\/atemschutz\/me\/medical\/5\/file/);
  assert.match(html, /wartet auf Bestätigung/);
  assert.match(html, /ohne PDF/);
});

test("Abzeichnen: offene Einträge mit Knopf, Namen der Abzeichnung, keine Notizen", () => {
  const { context, els } = load();
  vm.runInContext(`agt.cosign = { year: 2026, years: [2026], kinds: { strecke: "Streckendurchgang" }, entries: [
    { id: 1, person: "Beispiel, Anna", kind: "strecke", started_at: "2026-03-12T19:00:00", duration_min: 20, place: "Strecke",
      keyword: null, start_bar: 300, end_bar: 120, external: false, organisation: null, revision: 2, cosign: null },
    { id: 2, person: "Muster, Berta", kind: "strecke", started_at: "2026-03-13T19:00:00", duration_min: 25, place: null,
      keyword: null, start_bar: null, end_bar: null, external: false, organisation: null, revision: 1,
      cosign: { name: "Wehrführer, Willi", at: "2026-03-14 10:00:00", valid: true } }] };
    renderAgtCosign();`, context);
  const html = els["#view-agt_cosign"].innerHTML;
  assert.match(html, /Beispiel, Anna/);
  assert.match(html, /data-agt-cosign="sign" data-id="1" data-revision="2"/);
  assert.doesNotMatch(html, /Wehrführer, Willi/);                   // bereits abgezeichnete erst nach Umschalten
  vm.runInContext("agt.cosignOpen = true; renderAgtCosign();", context);
  assert.match(els["#view-agt_cosign"].innerHTML, /Wehrführer, Willi/);
  assert.match(els["#view-agt_cosign"].innerHTML, /data-agt-cosign="withdraw" data-id="2"/);
});
