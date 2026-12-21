// Einsatzliste: Laden, Filter und Sortierung (in der Adresse), Zeilen und Fahrzeugchips. Wird vor app.js geladen.

async function openIncident(key, year) {
  if (year && year !== state.year && state.years.includes(year)) {
    state.year = year;
    $("#year").value = String(year);
  }
  state.scrollTo = key;
  state.current = key;
  // Suche und Filter würden den Einsatz womöglich ausblenden
  clearListFilters();
  if (parseHash().view === "incidents") {
    state.expanded.add(key);
    await showView();
  } else {
    location.hash = "#incidents";            // der hashchange-Listener klappt state.scrollTo auf
  }
}
document.addEventListener("app:view", () => {
  if (!state.scrollTo || state.view !== "incidents") return;
  $(`#incident-table tr.row[data-id="${CSS.escape(state.scrollTo)}"]`)?.scrollIntoView({ block: "start", behavior: scrollBehavior() });
  state.scrollTo = null;
});

async function loadIncidents() {
  if (!state.incidents || state.incidents.year !== state.year) {
    const year = state.year, data = await api(`/api/incidents?year=${year}`);
    data.incidents = data.incidents.filter((i) => !pendingDeletes.has(i.id));   // gelöscht, Rückgängig noch möglich
    if (year === state.year) { state.incidents = data; state.selected.clear(); }
  }
}

// ------------------------------------------------------------ Einsätze: Filter, Sortierung, Adresse
// Filter und Sortierung stehen in der Adresse (#incidents?cat=B&month=3 …): Sie überstehen das Neuladen,
// lassen sich als Link weitergeben, und die Auswertung springt damit in die Liste.
const WEEKDAYS = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"];
const WINDOW_LABELS = { weekday_day: "Werktag, Tag", weekday_night: "Werktag, Nacht", weekend_day: "Sa/So/Feiertag, Tag",
  weekend_night: "Sa/So/Feiertag, Nacht" };
// Einsätze, denen eine Angabe fehlt (Übersicht → Datenvollständigkeit): Beschriftung und Prüfung je Schlüssel
const MISSING_LABELS = { duration: "ohne Einsatzdauer", turnout: "ohne Ausrückdauer", arrival: "ohne Eintreffzeit",
  crew: "ohne Besatzung", attendance: "ohne Anwesenheit", leader: "ohne Einheitsführung" };
const lacks = {
  duration: (e) => e.duration_min == null, turnout: (e) => e.turnout_min == null, arrival: (e) => e.arrival_min == null,
  crew: (e) => !(e.crew_total > 0), attendance: (e) => !e.people_count, leader: (e) => !e.unit_leader,
};

// Filter aus der Auswertung: Schlüssel in der Adresse -> Beschriftung des Filter-Chips
const ABORT_KIND_LABELS = { false_alarm: "Fehlalarm", standby: "Bereitstellung", not_needed: "nicht erforderlich", other: "sonstiger Grund" };
const LIST_FILTERS = {
  tenants: (v) => v.split(",").map((slug) => config.tenants.find((t) => t.slug === slug)?.name || slug).join(", "),
  month: (v) => new Date(2000, Number(v) - 1).toLocaleString("de-DE", { month: "long" }), weekday: (v) => WEEKDAYS[Number(v)] || v,
  hour: (v) => `${pad2(v)}–${pad2((Number(v) + 1) % 24)} Uhr`, area: (v) => v, level: (v) => `Alarmstufe ${v}`,
  missing: (v) => MISSING_LABELS[v] || v,
  slot: (v) => WINDOW_LABELS[v] || v, long: (v) => `Dauer ab ${v} Min.`, night: () => "nachts", weekend: () => "Sa/So/Feiertag",
  dur: (v) => { const [from, to] = v.split("-"); return to ? `Dauer ${from}–${to} Min.` : `Dauer ab ${from} Min.`; },
  abort: (v) => v === "any" ? "abgebrochen" : `Abbruch: ${v.split(",").map((k) => ABORT_KIND_LABELS[k] || k).join(", ")}`,
  system: (v) => v === "any" ? "Brandmeldeanlagen" : v === "-" ? "Anlage ohne Angabe" : `Anlage/Objekt ${v}`,
  vehicle: (v) => `Fahrzeug ${v}`, agt: () => "mit Atemschutz", fire: () => "Brandeinsätze",
  casualty: (v) => v.split(",").map((c) => CASUALTY_LABELS[c] || c).join(" / "),
  plan: () => "Eintreffen und Kräfte", window: (v) => WINDOW_LABELS[v] || v, late: (v) => `nicht innerhalb ${v} Min.`,
};

function parseHash() {
  const [view, query = ""] = location.hash.slice(1).split("?");
  return { view, params: new URLSearchParams(query) };
}

/** Adresse der Einsatzliste mit genau diesen Filtern (Werte undefined/null fallen weg). */
function listLink(filters) {
  // In der Gesamtansicht gilt die Auswahl der Wehren der Auswertung mit
  if (state.tenantFilter.size && !("tenants" in filters)) filters = { tenants: [...state.tenantFilter].sort().join(","), ...filters };
  const params = new URLSearchParams(Object.entries(filters).filter(([, v]) => v != null && v !== ""));
  return params.toString() ? `#incidents?${params}` : "#incidents";
}

/** Filter aus der Adresse übernehmen; ohne Parameter bleibt der aktuelle Stand (Klick auf den Reiter). */
function applyListParams(params) {
  if (!params.toString()) return;
  state.query = params.get("q") || "";
  state.category = params.get("cat") || "all";
  state.warnOnly = params.get("warn") === "1";
  state.todoOnly = params.get("todo") === "1";
  if (params.has("sort")) state.incidentSort = sortFrom(params.get("sort"));
  if (params.has("tenants")) state.tenantFilter = new Set(params.get("tenants").split(",").filter((slug) => config.tenants.some((t) => t.slug === slug)));
  state.filters = Object.fromEntries(Object.keys(LIST_FILTERS).filter((k) => k !== "tenants" && params.has(k)).map((k) => [k, params.get(k)]));
  $("#search").value = state.query;
}

function listParams() {
  const params = new URLSearchParams();
  if (state.query) params.set("q", state.query);
  if (state.category !== "all") params.set("cat", state.category);
  if (state.warnOnly) params.set("warn", "1");
  if (state.todoOnly) params.set("todo", "1");
  const { field, descending } = state.incidentSort;
  if (field !== "started_at" || !descending) params.set("sort", `${field}-${descending ? "desc" : "asc"}`);
  if (state.tenantFilter.size) params.set("tenants", [...state.tenantFilter].sort().join(","));
  for (const [k, v] of Object.entries(state.filters)) params.set(k, v);
  return params;
}

// Adresse an die Filter anpassen, ohne Eintrag im Verlauf und ohne hashchange
function syncHash() {
  if (state.view !== "incidents") return;
  const query = listParams().toString(), hash = `#incidents${query ? `?${query}` : ""}`;
  if (location.hash !== hash) history.replaceState(null, "", hash);
}

function clearListFilters() {
  state.query = "";
  state.category = "all";
  state.warnOnly = false;
  state.todoOnly = false;
  state.filters = {};
  state.tenantFilter.clear();
  $("#search").value = "";
}

// Zu erledigen: Prüfhinweise, fehlende Nr. oder ein offener Hinweis (Abweichung, Bericht fehlt …) zu diesem Einsatz
function todoReasons(e) {
  const reasons = [...(e.current_warnings || [])];
  if (e.number == null) reasons.push("Einsatznummer fehlt");
  const notices = typeof records === "undefined" ? [] : records.notices;
  for (const n of notices) if (n.incident_key === e.id) reasons.push(n.text);
  return reasons;
}

const levelOf = (keyword) => (keyword || "").charAt(1);
const startOf = (e) => e.started_at ? new Date(e.started_at) : null;
// Nicht erreicht: bei der Standardgrenze wie die Auswertung (on_time), sonst über die Eintreffzeit
const isLate = (e, limit) => limit === config.default_limit ? e.on_time === false : e.arrival_min > limit;

function matchesFilter(e) {
  if (state.category !== "all" && categoryOf(e.keyword) !== state.category) return false;
  if (state.warnOnly && !e.current_warnings?.length) return false;
  if (state.todoOnly && !todoReasons(e).length) return false;
  const f = state.filters, start = startOf(e);
  if (state.tenantFilter.size && !state.tenantFilter.has(e.tenant)) return false;
  if (f.month && start?.getMonth() + 1 !== Number(f.month)) return false;
  if (f.weekday && (start ? (start.getDay() + 6) % 7 : null) !== Number(f.weekday)) return false;
  if (f.hour && start?.getHours() !== Number(f.hour)) return false;
  if (f.area && e.area !== f.area) return false;
  if (f.level && levelOf(e.keyword) !== f.level) return false;
  if (f.missing && !lacks[f.missing]?.(e)) return false;
  if (f.slot && (!start || e.weekend_or_holiday !== f.slot.startsWith("weekend") || e.daytime !== f.slot.endsWith("_day"))) return false;
  if (f.long && !(e.duration_min >= Number(f.long))) return false;
  if (f.night && (e.daytime !== false || !e.started_at)) return false;
  if (f.weekend && !e.weekend_or_holiday) return false;
  if (f.dur) {
    const [from, to] = f.dur.split("-");
    if (e.duration_min == null || e.duration_min < Number(from) || (to && e.duration_min >= Number(to))) return false;
  }
  if (f.abort && !(f.abort === "any" ? e.abort_kind : f.abort.split(",").includes(e.abort_kind))) return false;
  if (f.system && (f.system === "any" ? e.alarm_key == null : e.alarm_key !== f.system)) return false;
  if (f.vehicle && !e.vehicles.some((v) => v.call_sign === f.vehicle && (v.alerted || v.departed || v.crew))) return false;
  if (f.agt && !(e.vehicles.some((v) => v.respiratory > 0) || e.people.some((p) => p.agt))) return false;
  if (f.fire && !e.is_fire) return false;
  if (f.casualty && !f.casualty.split(",").some((c) => e[c] > 0)) return false;
  // Eintreffen und Kräfte wie in der Auswertung: relevante Einsätze mit Eintreffzeit
  if ((f.plan || f.window || f.late) && !(e.plan_relevant && e.on_time != null)) return false;
  if (f.window && (e.weekend_or_holiday !== f.window.startsWith("weekend") || e.daytime !== f.window.endsWith("_day"))) return false;
  if (f.late && !isLate(e, Number(f.late))) return false;
  const query = state.query.trim().toLowerCase();
  if (!query) return true;
  const text = [incidentNumber(e), e.keyword, `${e.keyword}.${e.subcode}`, keywordName(e), e.description, e.place, e.unit_leader,
    formatDate(e.started_at), e.filename, ...e.people.map((p) => p.name)].join(" ").toLowerCase();
  return query.split(/\s+/).every((t) => text.includes(t));
}

// Sortierwert einer Spalte; fehlende Werte stehen immer am Ende
function sortValue(e, field) {
  if (field === "keyword") return e.keyword ? `${e.keyword}.${e.subcode || ""}` : null;
  return e[field] ?? null;
}

/** Einsätze, wie die Liste sie zeigt: gefiltert und sortiert (auch für j/k und Vor/Zurück). */
function visibleIncidents() {
  const { field, descending } = state.incidentSort;
  return state.incidents.incidents.filter(matchesFilter).sort((a, b) => {
    const x = sortValue(a, field), y = sortValue(b, field);
    if (x === null || y === null) return x === y ? 0 : x === null ? 1 : -1;
    const order = typeof x === "number" ? x - y : String(x).localeCompare(String(y), "de", { numeric: true });
    return (descending ? -order : order) || (b.started_at || "").localeCompare(a.started_at || "");
  });
}

// Lücken in den Einsatz-Nr. des Jahres je Wehr -> [{tenant, missing: "4, 9–12", without: 2}]
function numberGaps(list) {
  const byTenant = new Map();
  for (const e of list) {
    if (!byTenant.has(e.tenant)) byTenant.set(e.tenant, []);
    byTenant.get(e.tenant).push(e.number);
  }
  return [...byTenant].map(([tenant, numbers]) => {
    const present = [...new Set(numbers.filter((n) => n != null))].sort((a, b) => a - b);
    const ranges = [];
    let next = 1;
    for (const n of present) {
      if (n > next) ranges.push(n - 1 === next ? `${next}` : `${next}–${n - 1}`);
      next = n + 1;
    }
    const missing = ranges.length > 12 ? `${ranges.slice(0, 12).join(", ")}, …` : ranges.join(", ");
    return { tenant, missing, without: numbers.filter((n) => n == null).length };
  }).filter((g) => g.missing || g.without);
}

// Prüfhinweis über der Liste: fehlende Nr. und Einsätze ohne Nr. (in der Gesamtansicht je Wehr)
function renderNumberGaps(list) {
  const names = Object.fromEntries((config.tenants || []).map((t) => [t.slug, t.name]));
  const lines = numberGaps(list).map((g) => {
    const parts = [g.missing ? `Fehlende Nr.: ${g.missing}` : "", g.without ? `${plural(g.without, "Einsatz", "Einsätze")} ohne Nr.` : ""];
    return `${config.vg ? `<b>${esc(names[g.tenant] || g.tenant)}:</b> ` : ""}${parts.filter(Boolean).join(" · ")}`;
  });
  $("#number-gaps").innerHTML = lines.join("<br>");
  $("#number-gaps").hidden = !lines.length;
}

// Kopf der Liste: Sortierung, Filter aus der Auswertung, Prüfhinweise
function renderListControls(list) {
  const tenants = config.vg ? config.tenants : [];
  $("#tenant-filter").innerHTML = tenants.length > 1 ? `<div class="segments tenant-filter" role="group" aria-label="Wehren">
    <button type="button" data-tenant-filter="" class="${state.tenantFilter.size ? "" : "active"}">Alle Wehren</button>
    ${tenants.map((t) => `<button type="button" data-tenant-filter="${esc(t.slug)}" class="${state.tenantFilter.has(t.slug) ? "active" : ""}">${esc(t.name)}</button>`).join("")}
  </div>` : "";
  const { field, descending } = state.incidentSort;
  for (const th of $$("#incident-table [data-sort-incidents]")) {
    const active = th.dataset.sortIncidents === field;
    th.setAttribute("aria-sort", active ? (descending ? "descending" : "ascending") : "none");
    $(".sort-mark", th).textContent = active ? (descending ? " ▾" : " ▴") : "";
  }
  const warned = list.filter((e) => e.current_warnings?.length).length;
  const warn = $("#warn-filter");
  warn.classList.toggle("active", state.warnOnly);
  warn.setAttribute("aria-pressed", String(state.warnOnly));
  $(".count", warn).textContent = warned;
  const todo = $("#todo-filter");
  todo.classList.toggle("active", state.todoOnly);
  todo.setAttribute("aria-pressed", String(state.todoOnly));
  $(".count", todo).textContent = list.filter((e) => todoReasons(e).length).length;
  const chips = Object.entries(state.filters).map(([k, v]) =>
    `<span class="filter-chip">${esc(LIST_FILTERS[k](v))}<button type="button" data-remove-filter="${k}" aria-label="Filter ${esc(LIST_FILTERS[k](v))} entfernen">×</button></span>`);
  $("#active-filters").innerHTML = chips.length ? `<span class="small muted">aus der Auswertung:</span>${chips.join("")}
    <button type="button" class="btn btn-link btn-small" data-remove-filter="">alle Filter aufheben</button>` : "";
  $("#active-filters").hidden = !chips.length;
}

const isIdle = (v) => v.crew == null && !v.departed && !v.arrived;

// „Zu spät“ trägt Symbol und Text, nicht nur die Farbe (für Bildschirmleser als Text vorhanden)
const LATE_ICON = `<svg class="late-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3.5 2.8 19.5h18.4L12 3.5Z" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linejoin="round"/></svg>`;
const lateMark = (late, limit) => `${late ? LATE_ICON : ""}<span class="visually-hidden"> (${late ? "nicht " : ""}innerhalb von ${limit} Minuten)</span>`;

function vehicleChips(e) {
  return `<div class="vehicle-chips">${e.vehicles.map((v) => {
    const short = esc(v.call_sign.slice(3));
    if (isIdle(v)) return `<span role="img" aria-label="${esc(v.call_sign)}: nicht im Einsatz" data-tip="${esc(v.call_sign)}: nicht im Einsatz">${short}</span>`;
    const tip = `${esc(v.substitute || v.call_sign)} · Stärke ${orDash(v.crew)}\nEintreffen ${minutes(v.arrival_min)}`;
    return `<span class="on" role="img" aria-label="${tip.replaceAll("\n", ", ")}" data-tip="${tip}">${short}<b>${orDash(v.crew)}</b></span>`;
  }).join("")}</div>`;
}

function renderIncidents() {
  const list = state.incidents.incidents;
  const filters = [{ code: "all", name: "Alle" }, ...config.categories];
  const count = (code) => code === "all" ? list.length : list.filter((e) => categoryOf(e.keyword) === code).length;
  $("#category-filter").innerHTML = filters.map((c) =>
    `<button type="button" data-category="${c.code}" class="${state.category === c.code ? "active" : count(c.code) ? "" : "empty"}" aria-pressed="${state.category === c.code}" ${c.code !== "all" ? `data-tip="${c.name}"` : ""}>${c.code === "all" ? c.name : c.code}<span class="count">${count(c.code)}</span></button>`).join("");

  renderListControls(list);
  renderNumberGaps(list);
  // Auch bei leerer Liste (anderes Jahr): „Alle Einsätze löschen“ kann alle Jahre betreffen
  const bulk = can("incidents.bulk_delete") || list.some((e) => e.can_bulk_delete);
  if (!bulk) state.selecting = false;
  const selecting = state.selecting;
  for (const id of state.selected) if (!list.some((e) => e.id === id)) state.selected.delete(id);
  const select = $("#btn-select");
  select.hidden = !bulk;
  select.classList.toggle("active", selecting);
  select.textContent = selecting ? "Auswahl beenden" : "Auswählen";
  select.setAttribute("aria-pressed", String(selecting));
  $("#incident-table").classList.toggle("selecting", selecting);
  const visible = visibleIncidents();
  const limit = config.default_limit, withTenant = Boolean(config.vg);
  const tenantNames = Object.fromEntries(config.tenants.map((t) => [t.slug, t.name]));
  // Offenes Formular beim Neuzeichnen (Suche, Filter, andere Zeile) samt Eingaben behalten
  const formSelector = state.editing ? `[data-form="${CSS.escape(state.editing)}"]` : null;
  if (formSelector && $(formSelector)) state.editNode = $(formSelector);
  // Erste Seite plus alle aufgeklappten Einsätze (sonst verschwände die Zeile, die man gerade liest)
  const shown = visible.filter((e, i) => i < state.listLimit || state.expanded.has(e.id));
  $("#incident-table tbody").innerHTML = shown.map((e) => {
    const open = state.expanded.has(e.id);
    const arrival = e.arrival_min == null ? `<span class="muted">–</span>`
      : `<span class="arrival ${e.on_time ? "" : "late"}" data-tip="${e.on_time ? "innerhalb" : "nicht innerhalb"} von ${limit} Minuten">${minutes(e.arrival_min)}${lateMark(!e.on_time, limit)}</span>`;
    return `<tr class="row ${open ? "open" : ""}" data-id="${e.id}">
      <td>${selecting && e.can_bulk_delete ? `<label class="select-box"><input type="checkbox" data-select="${esc(e.id)}" ${state.selected.has(e.id) ? "checked" : ""} aria-label="Einsatz ${esc(incidentNumber(e))} vom ${formatDate(e.started_at)} auswählen"></label>` : ""}<button type="button" class="btn btn-light btn-small" aria-expanded="${open}" aria-label="Details zu Einsatz ${esc(incidentNumber(e))}">${esc(incidentNumber(e))}</button></td>
      <td><div>${formatDate(e.started_at)}</div><div class="time">${weekdayShort(e.started_at)} ${formatTime(e.started_at)}${e.weekend_or_holiday ? " · WE/FT" : ""}</div></td>
      <td><span class="keyword ${categoryOf(e.keyword).toLowerCase()}" ${keywordName(e) ? `data-tip="${esc(keywordName(e))}"` : ""}>${esc(e.keyword)}${e.subcode ? "." + esc(e.subcode) : ""}</span></td>
      <td><div class="incident-title">${esc(e.description)}${todoReasons(e).length ? ` <span class="todo-mark" role="img" aria-label="Zu erledigen: ${esc(todoReasons(e).join(", "))}" data-tip="${esc(todoReasons(e).join("\n"))}">●</span>` : ""}</div><div class="incident-place">${withTenant ? `<span class="tenant-badge">${esc(tenantNames[e.tenant] || e.tenant)}</span>` : ""}${esc(e.place)}</div></td>
      <td>${e.unit_leader ? esc(e.unit_leader) : `<span class="muted">–</span>`}</td>
      <td>${vehicleChips(e)}</td>
      <td class="right">${arrival}</td>
      <td class="right">${e.crew_total}</td>
      <td>${ICON_CHEVRON}</td>
    </tr>${open ? `<tr class="detail"><td colspan="9">${state.editing === e.id ? editForm(e) : incidentDetail(e)}</td></tr>` : ""}`;
  }).join("");
  if (formSelector && state.editNode && $(formSelector)) $(formSelector).replaceWith(state.editNode);
  const more = $("#incidents-more");
  more.hidden = shown.length >= visible.length;
  more.innerHTML = more.hidden ? "" : `<span class="small muted">${shown.length} von ${visible.length} Einsätzen</span>
    <button type="button" class="btn btn-light" data-list-more>Weitere ${Math.min(LIST_PAGE, visible.length - shown.length)} anzeigen</button>`;
  $("#incidents-empty").hidden = visible.length > 0;
  $("#incidents-empty").innerHTML = list.length && (state.query || state.category !== "all" || state.warnOnly || state.todoOnly || Object.keys(state.filters).length || state.tenantFilter.size)
    ? `Keine Einsätze zu diesen Filtern. <button type="button" class="btn btn-link btn-small" data-clear-filters>Alle Filter aufheben</button>`
    : "Keine Einsätze gefunden.";
  renderBulkActions();
  syncHash();
}

// ------------------------------------------------------------ Mehrere bzw. alle Einsätze löschen
// Nur mit dem Recht „incidents.bulk_delete“ (Wehrführung, Wehrleitung, Superadmin in der Gesamtansicht der VG).
// Endgültig, ohne „Rückgängig“: deshalb Rückfrage, beim Löschen aller Einsätze zusätzlich der Name als Bestätigung.
function bulkCandidates() { return visibleIncidents().filter((e) => e.can_bulk_delete); }

function renderBulkActions() {
  const bar = $("#bulk-actions");
  bar.hidden = !state.selecting;
  if (bar.hidden) { bar.innerHTML = ""; return; }
  const candidates = bulkCandidates(), count = state.selected.size;
  const all = candidates.length > 0 && candidates.every((e) => state.selected.has(e.id));
  bar.innerHTML = `<label class="toggle toggle-box"><input type="checkbox" id="select-visible" ${all ? "checked" : ""} ${candidates.length ? "" : "disabled"}>
      Alle ${candidates.length} Einsätze der Liste auswählen</label>
    <span class="small muted" role="status">${plural(count, "Einsatz", "Einsätze")} ausgewählt</span>
    <button type="button" class="btn btn-danger btn-small" data-bulk="delete-selected" ${count ? "" : "disabled"}>Ausgewählte löschen</button>
    ${count ? `<button type="button" class="btn btn-link btn-small" data-bulk="clear">Auswahl aufheben</button>` : ""}
    <span class="bulk-spacer"></span>
    <button type="button" class="btn btn-outline btn-small" data-bulk="delete-all">Alle Einsätze löschen …</button>`;
}

function selectVisible(checked) {
  for (const e of bulkCandidates()) state.selected[checked ? "add" : "delete"](e.id);
}

async function handleBulkAction(action) {
  if (action === "clear") { state.selected.clear(); renderIncidents(); return; }
  if (!await confirmLeaveEdit()) return;
  try {
    let result;
    if (action === "delete-selected") {
      const chosen = state.incidents.incidents.filter((e) => state.selected.has(e.id));
      if (!chosen.length || !await askConfirm({
        title: `${plural(chosen.length, "Einsatz", "Einsätze")} löschen?`,
        text: "Die ausgewählten Einsätze werden mit Fahrzeugen und Anwesenheit endgültig gelöscht. Das lässt sich nicht rückgängig machen.",
        confirm: `${plural(chosen.length, "Einsatz", "Einsätze")} löschen`, danger: true })) return;
      result = await apiJson("/api/incidents/delete", "POST",
        { incidents: chosen.map((e) => ({ id: e.id, revision: e.revision })) });
    } else if (action === "delete-all") {
      const answer = await askDeleteAll();
      if (!answer) return;
      result = await apiJson("/api/incidents/delete-all", "POST", answer);
    } else return;
    state.selected.clear();
    state.selecting = false;
    state.editing = null;
    state.editSnapshot = null;
    toast(`${plural(result.deleted, "Einsatz", "Einsätze")} gelöscht`);
    await reloadData();
  } catch (err) {
    state.incidents = null;
    await showView();
    await reportError("Die Einsätze wurden nicht gelöscht.", err, "Die Liste wurde neu geladen.");
  }
}

/** Rückfrage „Alle Einsätze löschen“: Jahr oder alle Jahre, Bestätigung mit dem Namen -> {year, confirm} oder null. */
function askDeleteAll() {
  const name = config.vg ? config.vg.name : config.tenant?.name || "";
  const where = config.vg ? `aller Wehren von ${name}, in denen Sie Einsätze gesammelt löschen dürfen` : `von ${name}`;
  return new Promise((resolve) => {
    const dialog = document.createElement("dialog");
    dialog.className = "dialog dialog-prompt";
    dialog.setAttribute("role", "alertdialog");
    dialog.setAttribute("aria-labelledby", "delete-all-title");
    dialog.innerHTML = `<div class="dialog-body"><h3 id="delete-all-title">Alle Einsätze löschen</h3>
      <p class="prompt-text">Löscht die Einsätze ${esc(where)} endgültig, mit Fahrzeugen und Anwesenheit. Das lässt sich nicht rückgängig machen. Personal, Übungsdienste und Einstellungen bleiben erhalten.</p>
      <fieldset class="field"><legend>Welche Einsätze?</legend>
        <label class="toggle"><input type="radio" name="delete-all-year" value="${state.year}" checked> nur ${state.year}</label>
        <label class="toggle"><input type="radio" name="delete-all-year" value=""> alle Jahre${state.years.length ? ` (${state.years.join(", ")})` : ""}</label>
      </fieldset>
      <label class="field"><span>Zur Bestätigung „${esc(name)}“ eingeben</span><input type="text" id="delete-all-name" autocomplete="off"></label>
      <div class="actions section-gap"><button type="button" class="btn btn-outline" data-answer="no">Abbrechen</button>
        <button type="button" class="btn btn-danger" data-answer="yes" disabled>Endgültig löschen</button></div></div>`;
    const input = $("#delete-all-name", dialog), confirmButton = $('[data-answer="yes"]', dialog);
    const matches = () => input.value.trim().toLocaleLowerCase("de") === name.trim().toLocaleLowerCase("de");
    input.addEventListener("input", () => { confirmButton.disabled = !matches(); });
    let answer = null;
    dialog.addEventListener("click", (e) => {
      const button = e.target.closest("[data-answer]");
      if (!button) return;
      if (button.dataset.answer === "yes" && matches()) {
        const year = $('[name="delete-all-year"]:checked', dialog).value;
        answer = { year: year ? Number(year) : null, confirm: input.value.trim() };
      }
      dialog.close();
    });
    dialog.addEventListener("close", () => { dialog.remove(); resolve(answer); });
    document.body.append(dialog);
    dialog.showModal();
    input.focus();
  });
}
