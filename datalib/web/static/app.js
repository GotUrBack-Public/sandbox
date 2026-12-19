"use strict";

/* Datalib web interface. Plain JavaScript, no external dependencies.
   All user data is inserted with textContent, never as HTML. */

const PAGE_SIZE = 50;
const REFRESH_MS = 10000;
const MAX_COLUMNS = 6;

const state = {
  me: null,
  collections: [],
  current: null,
  search: "",
  offset: 0,
  total: 0,
  items: [],
  editing: null, // {collection, id, version} when editing an existing record
  editorMode: "fields",
};

const $ = (id) => document.getElementById(id);

/* ------------------------------------------------------------ utilities */

function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value === undefined || value === null || value === false) continue;
    if (key === "class") node.className = value;
    else if (key === "text") node.textContent = value;
    else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (key in node && typeof value !== "string") node[key] = value;
    else node.setAttribute(key, value === true ? "" : value);
  }
  for (const child of children.flat()) {
    if (child === null || child === undefined || child === false) continue;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return node;
}

function formatTime(iso) {
  if (!iso) return "–";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleString("de-DE", { dateStyle: "short", timeStyle: "short" });
}

function preview(value) {
  if (value === null) return el("span", { class: "null", text: "leer" });
  if (typeof value === "boolean") return value ? "Ja" : "Nein";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

function toast(message, isError = false) {
  const node = el("div", { class: isError ? "toast error" : "toast", role: "status", text: message });
  $("toasts").append(node);
  setTimeout(() => node.remove(), isError ? 7000 : 3500);
}

function showError(target, message) {
  const node = $(target);
  node.textContent = message;
  node.hidden = !message;
}

const ERROR_TEXT = {
  wrong_code: "Der Login-Code ist falsch.",
  duplicate: "Diese ID gibt es in der Sammlung schon. Wähle eine andere ID oder bearbeite den bestehenden Datensatz.",
  not_found: "Der Datensatz existiert nicht mehr. Vielleicht hat ihn jemand gelöscht.",
  conflict: "Jemand anderes hat diesen Datensatz inzwischen geändert.",
  too_large: "Die Datei ist zu groß (maximal 10 MB).",
  csrf: "Die Anfrage wurde aus Sicherheitsgründen abgelehnt. Bitte lade die Seite neu.",
};

function describeError(error) {
  if (error.code === "locked") {
    const minutes = Math.max(1, Math.ceil((error.body.retry_after || 60) / 60));
    return `Zu viele falsche Versuche. Bitte warte etwa ${minutes} Minute(n).`;
  }
  if (error.code === "network") return "Keine Verbindung zum Server. Läuft Datalib noch?";
  if (ERROR_TEXT[error.code]) return ERROR_TEXT[error.code];
  return error.message || "Unbekannter Fehler.";
}

class ApiError extends Error {
  constructor(status, body) {
    super((body && body.detail) || `Fehler ${status}`);
    this.status = status;
    this.code = (body && body.error) || "error";
    this.body = body || {};
  }
}

async function api(method, path, body) {
  const options = { method, headers: { "X-Datalib-Request": "1" }, credentials: "same-origin" };
  if (body !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  let response;
  try {
    response = await fetch(path, options);
  } catch (_) {
    throw new ApiError(0, { error: "network" });
  }
  let data = null;
  const text = await response.text();
  if (text) {
    try { data = JSON.parse(text); } catch (_) { data = { detail: text }; }
  }
  if (response.status === 401 && path !== "/api/login") {
    showLogin();
    throw new ApiError(401, data);
  }
  if (!response.ok) throw new ApiError(response.status, data);
  return data;
}

function query(params) {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") search.set(key, value);
  }
  return search.toString();
}

/* ---------------------------------------------------------------- views */

function showLogin() {
  state.me = null;
  $("app-view").hidden = true;
  $("login-view").hidden = false;
  for (const dialog of document.querySelectorAll("dialog[open]")) dialog.close();
  const saved = localStorage.getItem("datalib-name");
  if (saved && !$("login-name").value) $("login-name").value = saved;
  ($("login-name").value ? $("login-code") : $("login-name")).focus();
}

async function showApp() {
  $("login-view").hidden = true;
  $("app-view").hidden = false;
  $("user-name").textContent = state.me.name;
  updateOnline();
  await loadCollections();
  const last = sessionStorage.getItem("datalib-collection");
  if (last && state.collections.some((c) => c.name === last)) selectCollection(last);
}

function updateOnline() {
  const others = (state.me.online || []).filter((name) => name !== state.me.name);
  $("online").textContent = others.length ? `Ebenfalls online: ${others.join(", ")}` : "";
}

/* ---------------------------------------------------------- collections */

async function loadCollections() {
  state.collections = await api("GET", "/api/collections");
  renderCollections();
}

function renderCollections() {
  const filter = $("collection-filter").value.trim().toLowerCase();
  const list = $("collection-list");
  list.replaceChildren();
  const visible = state.collections.filter((c) => c.name.toLowerCase().includes(filter));
  for (const collection of visible) {
    list.append(el("li", {},
      el("button", {
        type: "button",
        class: collection.name === state.current ? "active" : "",
        title: collection.name,
        onclick: () => selectCollection(collection.name),
      },
      el("span", { class: "name", text: collection.name }),
      el("span", { class: "badge", text: String(collection.count) }))));
  }
  $("collection-empty").hidden = state.collections.length > 0;
}

function selectCollection(name) {
  state.current = name;
  state.search = "";
  state.offset = 0;
  $("record-search").value = "";
  sessionStorage.setItem("datalib-collection", name);
  $("welcome").hidden = true;
  $("collection-view").hidden = false;
  $("collection-title").textContent = name;
  renderCollections();
  loadRecords();
}

function leaveCollection() {
  state.current = null;
  sessionStorage.removeItem("datalib-collection");
  $("collection-view").hidden = true;
  $("welcome").hidden = false;
  renderCollections();
}

/* -------------------------------------------------------------- records */

async function loadRecords() {
  if (!state.current) return;
  const requested = state.current;
  const result = await api("GET", "/api/records?" + query({
    collection: requested, search: state.search, limit: PAGE_SIZE, offset: state.offset,
  }));
  if (requested !== state.current) return;
  if (result.total > 0 && result.items.length === 0 && state.offset > 0) {
    state.offset = Math.max(0, state.offset - PAGE_SIZE);
    return loadRecords();
  }
  state.items = result.items;
  state.total = result.total;
  renderRecords();
}

function columnsFor(items) {
  const counts = new Map();
  for (const item of items) {
    for (const key of Object.keys(item.data)) counts.set(key, (counts.get(key) || 0) + 1);
  }
  return [...counts.entries()]
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .slice(0, MAX_COLUMNS)
    .map(([key]) => key);
}

function renderRecords() {
  const columns = columnsFor(state.items);
  const collection = state.collections.find((c) => c.name === state.current);
  const metaParts = [`${state.total} Datensätze${state.search ? " gefunden" : ""}`];
  if (collection && collection.updated_at) metaParts.push(`zuletzt geändert ${formatTime(collection.updated_at)}`);
  $("collection-meta").textContent = metaParts.join(" · ");

  $("records-head").replaceChildren(el("tr", {},
    el("th", { text: "ID" }),
    columns.map((c) => el("th", { text: c })),
    el("th", { text: "Geändert" }),
    el("th", {})));

  const body = $("records-body");
  body.replaceChildren();
  for (const item of state.items) {
    body.append(el("tr", { ondblclick: () => openEditor(item) },
      el("td", { class: "id-cell cell", text: item.id, title: item.id }),
      columns.map((c) => {
        const has = Object.prototype.hasOwnProperty.call(item.data, c);
        const shown = has ? preview(item.data[c]) : "";
        return el("td", { class: "cell", title: typeof shown === "string" ? shown : "" }, shown);
      }),
      el("td", { class: "small muted", text: `${formatTime(item.updated_at)}${item.updated_by ? " · " + item.updated_by : ""}` }),
      el("td", { class: "row-actions" },
        el("button", { type: "button", class: "link", text: "Bearbeiten", onclick: () => openEditor(item) }),
        el("button", { type: "button", class: "link danger-text", text: "Löschen", onclick: () => confirmDelete(item) }))));
  }

  const empty = $("records-empty");
  empty.hidden = state.items.length > 0;
  empty.textContent = state.search ? "Keine Treffer für diese Suche." : "Diese Sammlung ist leer.";

  const from = state.total ? state.offset + 1 : 0;
  const to = Math.min(state.offset + PAGE_SIZE, state.total);
  $("page-info").textContent = `${from}–${to} von ${state.total}`;
  $("page-prev").disabled = state.offset === 0;
  $("page-next").disabled = state.offset + PAGE_SIZE >= state.total;
}

async function confirmDelete(item) {
  const ok = await confirmDialog(
    "Datensatz löschen?",
    `„${item.id}“ wird aus „${state.current}“ gelöscht. Das lässt sich nicht rückgängig machen.`);
  if (!ok) return;
  try {
    await api("DELETE", "/api/record?" + query({ collection: state.current, id: item.id }));
    toast(`„${item.id}“ wurde gelöscht.`);
  } catch (error) {
    if (error.status !== 401) toast(describeError(error), true);
  }
  await refreshAll();
}

function confirmDialog(title, text) {
  const dialog = $("confirm-dialog");
  $("confirm-title").textContent = title;
  $("confirm-text").textContent = text;
  dialog.returnValue = "";
  dialog.showModal();
  return new Promise((resolve) => {
    dialog.addEventListener("close", () => resolve(dialog.returnValue === "ok"), { once: true });
  });
}

/* --------------------------------------------------------------- editor */

const TYPES = [
  ["text", "Text"],
  ["number", "Zahl"],
  ["boolean", "Ja/Nein"],
  ["null", "Leer"],
  ["json", "Liste/Objekt"],
];

function typeOf(value) {
  if (value === null) return "null";
  if (typeof value === "string") return "text";
  if (typeof value === "number") return "number";
  if (typeof value === "boolean") return "boolean";
  return "json";
}

function valueInput(type, value) {
  if (type === "boolean") {
    return el("select", { class: "value" },
      el("option", { value: "true", text: "Ja", selected: value === true }),
      el("option", { value: "false", text: "Nein", selected: value !== true }));
  }
  if (type === "null") return el("input", { class: "value", disabled: true, placeholder: "leer" });
  if (type === "json") {
    return el("textarea", { class: "value", rows: 2, spellcheck: "false",
      value: value === undefined ? "" : JSON.stringify(value, null, 2) });
  }
  return el("input", { class: "value", type: type === "number" ? "number" : "text", step: "any",
    value: value === undefined || value === null ? "" : String(value) });
}

function addFieldRow(key = "", value = "") {
  const type = typeOf(value);
  const select = el("select", { class: "type", "aria-label": "Typ" },
    TYPES.map(([v, label]) => el("option", { value: v, text: label, selected: v === type })));
  const row = el("div", { class: "field-row" },
    el("input", { class: "key", value: key, placeholder: "z. B. name", "aria-label": "Feldname" }),
    select,
    valueInput(type, value),
    el("button", { type: "button", class: "ghost remove", title: "Feld entfernen",
      "aria-label": "Feld entfernen", text: "✕", onclick: () => row.remove() }));
  select.addEventListener("change", () => {
    const old = row.querySelector(".value");
    let carried;
    if (select.value === "text") carried = old.value;
    if (select.value === "number" && old.value !== "" && !Number.isNaN(Number(old.value))) carried = Number(old.value);
    old.replaceWith(valueInput(select.value, carried));
  });
  $("field-rows").append(row);
  return row;
}

function readFields() {
  const data = {};
  const rows = [...$("field-rows").querySelectorAll(".field-row")];
  rows.forEach((row, index) => {
    const key = row.querySelector(".key").value.trim();
    const type = row.querySelector(".type").value;
    const input = row.querySelector(".value");
    const label = key || `Feld ${index + 1}`;
    if (!key) {
      if (type === "text" && input.value === "") return; // untouched empty row
      throw new Error(`${label}: Bitte einen Feldnamen eingeben.`);
    }
    if (Object.prototype.hasOwnProperty.call(data, key)) throw new Error(`Der Feldname „${key}“ kommt doppelt vor.`);
    if (type === "text") data[key] = input.value;
    else if (type === "number") {
      if (input.value.trim() === "" || !Number.isFinite(Number(input.value))) throw new Error(`„${key}“: Bitte eine gültige Zahl eingeben.`);
      data[key] = Number(input.value);
    } else if (type === "boolean") data[key] = input.value === "true";
    else if (type === "null") data[key] = null;
    else {
      try { data[key] = JSON.parse(input.value); } catch (_) {
        throw new Error(`„${key}“: Kein gültiges JSON (z. B. ["a", "b"] oder {"x": 1}).`);
      }
    }
  });
  return data;
}

function readJson() {
  let data;
  try { data = JSON.parse($("record-json").value || "{}"); } catch (error) {
    throw new Error("Kein gültiges JSON: " + error.message);
  }
  if (data === null || typeof data !== "object" || Array.isArray(data)) {
    throw new Error("Die Daten müssen ein JSON-Objekt sein, z. B. {\"name\": \"Ada\"}.");
  }
  return data;
}

function fillFields(data) {
  $("field-rows").replaceChildren();
  const entries = Object.entries(data);
  if (entries.length === 0) addFieldRow();
  for (const [key, value] of entries) addFieldRow(key, value);
}

function setEditorMode(mode) {
  if (mode === state.editorMode) return;
  try {
    if (mode === "json") $("record-json").value = JSON.stringify(readFields(), null, 2);
    else fillFields(readJson());
  } catch (error) {
    showError("record-error", error.message);
    return;
  }
  showError("record-error", "");
  state.editorMode = mode;
  $("fields-panel").hidden = mode !== "fields";
  $("json-panel").hidden = mode !== "json";
  $("tab-fields").setAttribute("aria-selected", String(mode === "fields"));
  $("tab-json").setAttribute("aria-selected", String(mode === "json"));
}

function openEditor(item, { newCollection = false } = {}) {
  state.editing = item ? { collection: state.current, id: item.id, version: item.version } : null;
  state.editorMode = "fields";
  $("fields-panel").hidden = false;
  $("json-panel").hidden = true;
  $("tab-fields").setAttribute("aria-selected", "true");
  $("tab-json").setAttribute("aria-selected", "false");
  showError("record-error", "");

  $("record-dialog-title").textContent = item ? "Datensatz bearbeiten" : (newCollection ? "Neue Sammlung" : "Neuer Datensatz");
  $("record-collection").value = newCollection ? "" : state.current || "";
  $("record-collection").disabled = Boolean(item) || (!newCollection && Boolean(state.current));
  $("record-id").value = item ? item.id : "";
  $("record-id").disabled = Boolean(item);
  $("record-meta").textContent = item
    ? `Version ${item.version} · erstellt ${formatTime(item.created_at)} · geändert ${formatTime(item.updated_at)}${item.updated_by ? " von " + item.updated_by : ""}`
    : newCollection ? "Eine Sammlung entsteht mit ihrem ersten Datensatz." : "";
  fillFields(item ? item.data : {});
  $("record-dialog").showModal();
  (newCollection ? $("record-collection") : item ? $("field-rows").querySelector("input") : $("record-id"))?.focus();
}

async function saveRecord(event) {
  event.preventDefault();
  showError("record-error", "");
  let data;
  try {
    data = state.editorMode === "json" ? readJson() : readFields();
  } catch (error) {
    showError("record-error", error.message);
    return;
  }
  const collection = $("record-collection").value.trim();
  const id = $("record-id").value.trim();
  if (!collection) return showError("record-error", "Bitte einen Namen für die Sammlung eingeben.");
  if (!id) return showError("record-error", "Bitte eine ID eingeben.");

  $("record-save").disabled = true;
  try {
    if (state.editing) {
      await api("PUT", "/api/record", { collection: state.editing.collection, id: state.editing.id, data, version: state.editing.version });
      toast(`„${id}“ wurde gespeichert.`);
    } else {
      await api("POST", "/api/record", { collection, id, data });
      toast(`„${id}“ wurde angelegt.`);
    }
    $("record-dialog").close();
    await loadCollections();
    if (collection !== state.current) selectCollection(collection);
    else await loadRecords();
  } catch (error) {
    if (error.code === "conflict" && error.body.current) {
      const current = error.body.current;
      state.editing.version = current.version;
      showError("record-error",
        `${ERROR_TEXT.conflict} ${current.updated_by ? "Geändert von " + current.updated_by + ". " : ""}` +
        "Der aktuelle Stand wurde geladen. Prüfe ihn und speichere erneut.");
      if (state.editorMode === "json") $("record-json").value = JSON.stringify(current.data, null, 2);
      else fillFields(current.data);
    } else if (error.status !== 401) {
      showError("record-error", describeError(error));
    }
  } finally {
    $("record-save").disabled = false;
  }
}

/* ------------------------------------------------------ import / export */

function exportCollection(format) {
  if (!state.current) return;
  const link = el("a", { href: "/api/export?" + query({ collection: state.current, format }), download: "" });
  document.body.append(link);
  link.click();
  link.remove();
}

function openImport() {
  $("import-form").reset();
  showError("import-error", "");
  $("import-dialog").showModal();
}

async function runImport(event) {
  event.preventDefault();
  const file = $("import-file").files[0];
  if (!file) return showError("import-error", "Bitte eine Datei auswählen.");
  if (file.size > 10 * 1024 * 1024) return showError("import-error", ERROR_TEXT.too_large);
  const name = file.name.toLowerCase();
  const format = name.endsWith(".csv") ? "csv" : name.endsWith(".json") ? "json" : null;
  if (!format) return showError("import-error", "Bitte eine .json- oder .csv-Datei wählen.");
  try {
    const content = await file.text();
    const result = await api("POST", "/api/import", {
      collection: state.current, format, content, mode: $("import-mode").value,
    });
    $("import-dialog").close();
    toast(`Import fertig: ${result.created} neu, ${result.updated} überschrieben, ${result.skipped} übersprungen.`);
    await refreshAll();
  } catch (error) {
    if (error.status !== 401) showError("import-error", describeError(error));
  }
}

/* ------------------------------------------------------------- activity */

const ACTION_TEXT = {
  login: "angemeldet", logout: "abgemeldet", create: "angelegt", update: "geändert",
  delete: "gelöscht", import: "importiert", export: "exportiert",
};

async function openActivity() {
  try {
    const entries = await api("GET", "/api/activity?limit=200");
    const body = $("activity-body");
    body.replaceChildren();
    for (const entry of entries) {
      body.append(el("tr", {},
        el("td", { class: "small", text: formatTime(entry.timestamp) }),
        el("td", { text: entry.actor }),
        el("td", { text: ACTION_TEXT[entry.action] || entry.action }),
        el("td", { class: "cell", text: entry.collection || "" }),
        el("td", { class: "cell", text: entry.record_id || "" })));
    }
    if (!entries.length) body.append(el("tr", {}, el("td", { colspan: 5, class: "empty", text: "Noch keine Aktivität." })));
    $("activity-dialog").showModal();
  } catch (error) {
    if (error.status !== 401) toast(describeError(error), true);
  }
}

/* -------------------------------------------------------------- refresh */

async function refreshAll() {
  try {
    state.me = await api("GET", "/api/me");
    updateOnline();
    await loadCollections();
    if (state.current && !state.collections.some((c) => c.name === state.current)) leaveCollection();
    else await loadRecords();
  } catch (error) {
    if (error.status !== 401 && error.code !== "network") toast(describeError(error), true);
  }
}

function startAutoRefresh() {
  setInterval(() => {
    if (!state.me || document.hidden || document.querySelector("dialog[open]")) return;
    refreshAll();
  }, REFRESH_MS);
}

/* ---------------------------------------------------------------- login */

async function login(event) {
  event.preventDefault();
  showError("login-error", "");
  const name = $("login-name").value.trim();
  const code = $("login-code").value.trim();
  if (!name) return showError("login-error", "Bitte gib deinen Namen ein.");
  if (!code) return showError("login-error", "Bitte gib den Login-Code ein.");
  $("login-submit").disabled = true;
  try {
    await api("POST", "/api/login", { name, code });
    localStorage.setItem("datalib-name", name);
    $("login-code").value = "";
    state.me = await api("GET", "/api/me");
    await showApp();
  } catch (error) {
    showError("login-error", describeError(error));
    $("login-code").select();
  } finally {
    $("login-submit").disabled = false;
  }
}

async function logout() {
  try { await api("POST", "/api/logout"); } catch (_) { /* ignore */ }
  state.current = null;
  sessionStorage.removeItem("datalib-collection");
  leaveCollection();
  showLogin();
}

/* ---------------------------------------------------------------- setup */

function debounce(fn, ms) {
  let timer;
  return (...args) => { clearTimeout(timer); timer = setTimeout(() => fn(...args), ms); };
}

function bindEvents() {
  $("login-form").addEventListener("submit", login);
  $("logout-button").addEventListener("click", logout);
  $("activity-button").addEventListener("click", openActivity);
  $("collection-filter").addEventListener("input", renderCollections);
  $("new-collection-button").addEventListener("click", () => openEditor(null, { newCollection: true }));
  $("new-record-button").addEventListener("click", () => openEditor(null));
  $("record-form").addEventListener("submit", saveRecord);
  $("add-field").addEventListener("click", () => addFieldRow().querySelector(".key").focus());
  $("tab-fields").addEventListener("click", () => setEditorMode("fields"));
  $("tab-json").addEventListener("click", () => setEditorMode("json"));
  $("import-button").addEventListener("click", openImport);
  $("import-form").addEventListener("submit", runImport);
  $("export-json").addEventListener("click", () => exportCollection("json"));
  $("export-csv").addEventListener("click", () => exportCollection("csv"));
  $("record-search").addEventListener("input", debounce(() => {
    state.search = $("record-search").value.trim();
    state.offset = 0;
    loadRecords().catch((error) => error.status !== 401 && toast(describeError(error), true));
  }, 250));
  $("page-prev").addEventListener("click", () => { state.offset = Math.max(0, state.offset - PAGE_SIZE); loadRecords(); });
  $("page-next").addEventListener("click", () => { state.offset += PAGE_SIZE; loadRecords(); });
  for (const button of document.querySelectorAll("[data-close]")) {
    button.addEventListener("click", () => button.closest("dialog").close());
  }
}

async function init() {
  bindEvents();
  startAutoRefresh();
  try {
    state.me = await api("GET", "/api/me");
    await showApp();
  } catch (error) {
    if (error.status !== 401) {
      showLogin();
      showError("login-error", describeError(error));
    }
  }
}

document.addEventListener("DOMContentLoaded", init);
