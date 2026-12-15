"use strict";
// CCJE Research Platform — dashboard. No external libraries; everything stays on this machine.

const THEMES = ["light", "dark", "auto"];
function getTheme() { try { return localStorage.getItem("ccje-theme") || "light"; } catch (e) { return "light"; } }
function setTheme(t) { document.documentElement.dataset.theme = t; try { localStorage.setItem("ccje-theme", t); } catch (e) { /* private window */ } }
setTheme(getTheme());

// Wipes everything remembered about the last person (open page, filters, AI chat, cached records).
function resetState() { Object.assign(S, { view: "overview", cache: {}, filters: {}, sort: {}, chat: [], notice: null }); }

const S = { user: null, schema: null, view: "overview", cache: {}, filters: {}, sort: {} };
const VIEWS = [
  ["overview", "Overview"], ["ai", "Ask AI"], ["student", "Student research"], ["faculty", "Faculty research"],
  ["schedule", "Defense schedule"], ["committee", "Committee tasks"], ["training", "Faculty training"],
  ["grants", "Grants"], ["-"], ["quality", "Data quality"], ["audit", "Activity log"], ["users", "Users"],
];
const FILTER_KEYS = ["academic_year", "research_status", "program", "trimester", "research_type", "status", "priority"];

const logo = (cls = "logo") => h("img", { src: "/static/crest.png", alt: "College of Criminal Justice Education seal", class: cls });

// ---------- helpers ----------
const put = (el, ...kids) => el.append(...kids.flat().filter((k) => k != null && k !== false));
function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "class") el.className = v;
    else if (k === "style") el.style.cssText = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const c of kids.flat()) if (c != null && c !== false) el.append(c instanceof Node ? c : String(c));
  return el;
}
async function api(path, opts = {}) {
  const res = await fetch(path, {
    method: opts.method || "GET", credentials: "same-origin",
    headers: opts.body ? { "Content-Type": "application/json" } : {},
    body: opts.body ? JSON.stringify(opts.body) : undefined,
  });
  if (res.status === 401 && path !== "/api/login") { S.user = null; render(); throw new Error("Signed out"); }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `Error ${res.status}`);
  return data;
}
function toast(msg) {
  const t = h("div", { class: "toast", role: "status" }, msg);
  document.body.append(t); setTimeout(() => t.remove(), 2600);
}
const fieldsOf = (kind) => S.schema[kind].fields;
const labelOf = (kind, key) => (fieldsOf(kind).find((f) => f.key === key) || { label: key }).label;
const typeOf = (kind, key) => (fieldsOf(kind).find((f) => f.key === key) || {}).type;
function show(v, type) {
  if (v == null || v === "") return "";
  if (Array.isArray(v)) return v.join(", ");
  if (type === "boolean") return v ? "Yes" : "No";
  return String(v);
}
function statusPill(v) {
  if (!v) return h("span", { class: "pill warn" }, "Not set");
  const ok = /complet|published|done/i.test(v);
  return h("span", { class: "pill" + (ok ? " ok" : "") }, v);
}
async function load(kind, force) {
  if (!S.cache[kind] || force) S.cache[kind] = await api(`/api/records/${kind}`);
  return S.cache[kind];
}

// ---------- top level ----------
async function boot() {
  const me = await api("/api/me");
  S.user = me.user ? me : null;
  if (S.user && !S.user.must_change) S.schema = await api("/api/schema");
  if (!S.user) S.setup = await api("/api/setup");
  render();
}
function render() {
  const root = document.getElementById("app");
  root.replaceChildren(!S.user ? (S.setup && S.setup.needs_setup ? setupView() : S.registering ? registerView() : loginView())
    : S.user.must_change ? passwordView() : shell());
}

function loginView() {
  const err = h("div", { class: "err", role: "alert" });
  const u = h("input", { type: "text", autocomplete: "username", required: true });
  const p = h("input", { type: "password", autocomplete: "current-password", required: true });
  const sentNote = S.registered ? h("div", { class: "note ok" }, "Request sent. An administrator must approve it before you can sign in.") : null;
  return h("div", { class: "login" },
    h("form", {
      onsubmit: async (e) => {
        e.preventDefault(); err.textContent = "";
        if (sentNote) sentNote.remove();
        try {
          S.user = await api("/api/login", { method: "POST", body: { username: u.value, password: p.value } });
          resetState();
          if (!S.user.must_change) S.schema = await api("/api/schema");
          render();
        } catch (x) { err.textContent = x.message; }
      },
    },
      logo("logo login-logo"),
      h("h1", {}, "CCJE Research Platform"),
      h("p", {}, "College of Criminal Justice Education · authorized users only"),
      h("label", { class: "f" }, "Username", u),
      h("label", { class: "f" }, "Password", p),
      err,
      sentNote,
      h("button", { class: "btn primary", type: "submit" }, "Sign in"),
      h("p", { class: "alt" }, "No account yet? ",
        h("button", { class: "linkbtn", type: "button", onclick: () => { S.registering = true; S.registered = false; render(); } }, "Register"))));
}

function registerView() {
  const err = h("div", { class: "err", role: "alert" });
  const name = h("input", { type: "text", autocomplete: "name", required: true });
  const user = h("input", { type: "text", autocomplete: "username", required: true });
  const pw = h("input", { type: "password", autocomplete: "new-password", required: true });
  const pw2 = h("input", { type: "password", autocomplete: "new-password", required: true });
  return h("div", { class: "login" },
    h("form", {
      onsubmit: async (e) => {
        e.preventDefault(); err.textContent = "";
        if (pw.value !== pw2.value) { err.textContent = "The two passwords don't match."; return; }
        try {
          await api("/api/register", { method: "POST", body: { display_name: name.value, username: user.value, password: pw.value } });
          S.registering = false; S.registered = true; render();
        } catch (x) { err.textContent = x.message; }
      },
    },
      logo("logo login-logo"),
      h("h1", {}, "Register"),
      h("p", {}, "Ask for access. You can sign in once an administrator approves your request."),
      field("Your name", name), field("Username", user),
      field("Password (at least 10 characters)", pw), field("Repeat password", pw2),
      err, h("button", { class: "btn primary", type: "submit" }, "Send request"),
      h("p", { class: "alt" }, h("button", { class: "linkbtn", type: "button", onclick: () => { S.registering = false; render(); } }, "Back to sign in"))));
}

function shell() {
  if (S.view === "users" && S.user.role !== "admin") S.view = "overview";
  const main = h("main", { class: "main" });
  const nav = h("nav", { class: "nav", "aria-label": "Sections" });
  for (const [key, label] of VIEWS) {
    if (key === "-") { nav.append(h("div", { class: "sep" })); continue; }
    if (key === "users" && S.user.role !== "admin") continue;
    nav.append(h("button", {
      class: S.view === key ? "on" : "", "aria-current": S.view === key ? "page" : null,
      onclick: () => { S.view = key; render(); },
    }, label, key === "users" && S.user.pending ? h("span", { class: "badge" }, S.user.pending) : S.cache[key] ? h("span", { class: "n" }, S.cache[key].length) : null));
  }
  const side = h("aside", { class: "side" },
    h("div", { class: "brand" }, logo("logo side-logo"), h("div", {}, h("b", {}, "CCJE Research Platform"), h("span", {}, "University of the Cordilleras"))),
    nav,
    h("div", { class: "foot" },
      h("a", { class: "btn small", href: "/api/export.xlsx" }, "Export to Excel"),
      h("button", { class: "btn small", onclick: () => { const t = THEMES[(THEMES.indexOf(getTheme()) + 1) % 3]; setTheme(t); render(); } },
        "Theme: " + getTheme()[0].toUpperCase() + getTheme().slice(1)),
      h("span", {}, "Signed in as ", h("b", {}, S.user.name), S.user.role === "admin" ? " (admin)" : ""),
      h("button", { class: "btn small", onclick: () => changePasswordModal() }, "Change password"),
      h("button", { class: "btn small", onclick: async () => { await api("/api/logout", { method: "POST" }); S.user = null; resetState(); S.setup = await api("/api/setup"); render(); } }, "Sign out")));
  const views = { overview: overviewView, ai: aiView, users: usersView, quality: qualityView, audit: auditView };
  (views[S.view] || tableView)(main, S.view).catch((e) => put(main, h("p", { class: "err" }, e.message)));
  return h("div", { class: "shell" }, side, main);
}

// ---------- overview ----------
function bars(title, rows) {
  const max = Math.max(1, ...rows.map((r) => r.count));
  return h("section", { class: "card" }, h("h3", {}, title),
    rows.length ? h("div", { class: "bars" }, rows.map((r) =>
      h("div", { class: "bar", title: `${r.label}: ${r.count}` },
        h("span", { class: "lab" }, r.label),
        h("span", { class: "track" }, h("span", { class: "fill", style: `width:${(r.count / max) * 100}%` })),
        h("span", { class: "num" }, r.count)))) : h("div", { class: "empty" }, "No data yet"));
}
async function overviewView(main) {
  const s = await api("/api/stats");
  const research = s.counts.student + s.faculty_with_research;
  put(main, 
    h("div", { class: "head" }, h("div", {}, h("h2", {}, "Overview"), h("p", {}, "CCJE research at a glance"))),
    h("div", { class: "tiles" },
      tile(s.counts.student, "Student research"),
      tile(s.faculty_with_research, `Faculty research (${s.faculty_people} faculty listed)`),
      tile(s.completed, "Marked completed"),
      tile(`${s.with_abstract}/${research}`, "Have an abstract"),
      tile(`${s.with_paper}/${research}`, "Have a full-paper link"),
      tile(s.counts.schedule, "Defense schedule entries")),
    s.with_abstract < research ? h("div", { class: "note" },
      `${research - s.with_abstract} research records have no abstract. AI summaries work best with abstracts or full papers. See Data quality.`) : null,
    h("div", { class: "grid2" },
      bars("Student research by academic year", s.student_by_year),
      bars("Student research by program", s.student_by_program),
      bars("Student research by status", s.student_by_status),
      bars("Student research by type", s.student_by_type),
      bars("Most advisees (student research)", s.student_by_adviser),
      bars("Faculty research by program", s.faculty_by_program)));
  function tile(v, l) { return h("div", { class: "tile" }, h("div", { class: "v" }, v), h("div", { class: "l" }, l)); }
}

// ---------- tables ----------
async function tableView(main, kind) {
  const sch = S.schema[kind];
  const all = await load(kind);
  const cols = sch.list_columns;
  const f = (S.filters[kind] ||= { q: "" });
  const filterKeys = FILTER_KEYS.filter((k) => sch.fields.some((x) => x.key === k) && all.some((r) => r[k]));

  const tbody = h("tbody");
  const count = h("div", { class: "count" });
  let shown = all.length;
  const draw = () => {
    const q = f.q.trim().toLowerCase();
    let rows = all.filter((r) => filterKeys.every((k) => !f[k] || (f[k] === "__none" ? !r[k] : r[k] === f[k])));
    if (q) rows = rows.filter((r) => Object.values(r).some((v) => show(v).toLowerCase().includes(q)));
    const st = S.sort[kind];
    if (st) rows.sort((a, b) => show(a[st.key]).localeCompare(show(b[st.key]), undefined, { numeric: true }) * st.dir);
    tbody.replaceChildren(...rows.map((r) => h("tr", { tabindex: 0, onclick: () => openRecord(kind, r), onkeydown: (e) => e.key === "Enter" && openRecord(kind, r) },
      cols.map((c) => {
        if (/status$/.test(c)) return h("td", {}, statusPill(r[c]));
        return h("td", { class: c === sch.title_key ? "title" : "", style: c === "research_id" ? "white-space:nowrap" : null }, show(r[c], typeOf(kind, c)));
      }))));
    shown = rows.length;
    count.textContent = `${rows.length} of ${all.length} records`;
    if (!rows.length) tbody.append(h("tr", {}, h("td", { colspan: cols.length, class: "empty" }, all.length ? "No records match." : "No records yet.")));
  };
  const search = h("input", { type: "text", placeholder: "Search titles, names, anything…", value: f.q, "aria-label": "Search", oninput: (e) => { f.q = e.target.value; draw(); } });
  const selects = filterKeys.map((k) => {
    const vals = [...new Set(all.map((r) => r[k]).filter(Boolean))].sort();
    const sel = h("select", { "aria-label": labelOf(kind, k), onchange: (e) => { f[k] = e.target.value; draw(); } },
      h("option", { value: "" }, `All: ${labelOf(kind, k)}`), vals.map((v) => h("option", { value: v }, v)), h("option", { value: "__none" }, "Not set"));
    sel.value = f[k] || "";
    return sel;
  });
  put(main, 
    h("div", { class: "head" }, h("div", {}, h("h2", {}, sch.label), h("p", {}, "Click a row to view or edit."))),
    h("div", { class: "bar-tools" }, search, selects, h("span", { class: "sp" }),
      h("button", { class: "btn", onclick: () => pdfModal(kind, f, filterKeys, () => shown) }, "Export PDF"),
      h("button", { class: "btn primary", onclick: () => openRecord(kind, null) }, "+ Add record")),
    count,
    h("div", { class: "tablewrap" }, h("table", {},
      h("thead", {}, h("tr", {}, cols.map((c) => h("th", {
        scope: "col", onclick: () => {
          const cur = S.sort[kind]; S.sort[kind] = { key: c, dir: cur && cur.key === c ? -cur.dir : 1 }; draw();
        },
      }, labelOf(kind, c))))), tbody)));
  draw();
}

// ---------- PDF export of what's on screen ----------
function pdfModal(kind, f, filterKeys, getCount) {
  const sch = S.schema[kind];
  const boxes = sch.fields.filter((x) => !["updated_by", "last_updated"].includes(x.key)).map((x) => {
    const cb = h("input", { type: "checkbox", value: x.key }); cb.checked = sch.list_columns.includes(x.key);
    return h("label", { class: "chk" }, cb, x.label);
  });
  const active = filterKeys.filter((k) => f[k]).map((k) => `${labelOf(kind, k)}: ${f[k] === "__none" ? "Not set" : f[k]}`);
  if (f.q && f.q.trim()) active.push(`Search: “${f.q.trim()}”`);
  const err = h("div", { class: "err", role: "alert" });
  modal(`Export ${sch.label} as PDF`, h("div", { class: "mform" },
    h("p", { class: "muted", style: "margin:0" }, `${getCount()} record${getCount() === 1 ? "" : "s"} will be included. `,
      active.length ? "Current filters: " + active.join(" · ") + "." : "No filters are set, so this exports everything. Use the filters and search on the page first to narrow it down."),
    h("b", {}, "Details to include"), h("div", { class: "colpick" }, boxes), err),
    (close) => [h("button", { class: "btn", onclick: close }, "Cancel"), h("button", { class: "btn primary", onclick: () => {
      const cols = boxes.map((l) => l.firstChild).filter((c) => c.checked).map((c) => c.value);
      if (!cols.length) { err.textContent = "Pick at least one detail."; return; }
      if (cols.length > 12) { err.textContent = "Pick 12 or fewer so the page stays readable."; return; }
      const p = new URLSearchParams({ kind, cols: cols.join(",") });
      for (const k of filterKeys) if (f[k]) p.set(k, f[k]);
      if (f.q && f.q.trim()) p.set("q", f.q.trim());
      const st = S.sort[kind]; if (st) { p.set("sort", st.key); p.set("dir", st.dir); }
      close(); location.href = "/api/export.pdf?" + p.toString();
    } }, "Download PDF")]);
}

// ---------- attachments on a record ----------
function attachments(kind, rec) {
  const list = h("div", { class: "files" });
  const err = h("div", { class: "err", role: "alert" });
  const fi = h("input", { type: "file", accept: ".pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.png,.jpg,.jpeg,.txt,.csv" });
  const size = (n) => n > 1048576 ? (n / 1048576).toFixed(1) + " MB" : Math.max(1, Math.round(n / 1024)) + " KB";
  const refresh = async () => {
    const files = await api(`/api/records/${kind}/${rec.id}/files`);
    list.replaceChildren(...(files.length ? files.map((x) => {
      let armed = false;
      return h("div", { class: "frow" },
        h("span", {}, h("a", { href: `/api/files/${x.id}` }, x.name), h("small", {}, ` · ${size(x.size)} · ${x.uploaded_by}, ${x.uploaded_at.slice(0, 10)}`)),
        h("button", { class: "btn small danger", onclick: async (e) => {
          if (!armed) { armed = true; e.target.textContent = "Click again"; setTimeout(() => { armed = false; e.target.textContent = "Remove"; }, 3000); return; }
          try { await api(`/api/files/${x.id}`, { method: "DELETE" }); refresh(); } catch (z) { err.textContent = z.message; }
        } }, "Remove"));
    }) : [h("span", { class: "muted" }, "No files attached yet.")]));
  };
  const upload = async () => {
    err.textContent = "";
    if (!fi.files[0]) { err.textContent = "Choose a file first."; return; }
    const fd = new FormData(); fd.append("file", fi.files[0]);
    up.disabled = true;
    try {
      const res = await fetch(`/api/records/${kind}/${rec.id}/files`, { method: "POST", credentials: "same-origin", body: fd });
      if (res.status === 401) { S.user = null; render(); return; }
      const d = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(d.error || `Error ${res.status}`);
      fi.value = ""; toast("File attached"); await refresh();
    } catch (z) { err.textContent = z.message; }
    up.disabled = false;
  };
  const up = h("button", { class: "btn small", type: "button", onclick: upload }, "Attach");
  refresh().catch((z) => { err.textContent = z.message; });
  return h("div", { class: "f wide attach" }, "Attachments (full paper, forms, scans)", list,
    h("div", { class: "frow" }, fi, up), err,
    h("small", { class: "muted" }, "PDF, Word, Excel, PowerPoint, images or text, up to 25 MB. Stored only on the computer running the platform."));
}

// ---------- record drawer ----------
function openRecord(kind, rec) {
  const sch = S.schema[kind];
  const isNew = !rec;
  rec = rec || {};
  const inputs = {};
  const err = h("div", { class: "err", role: "alert" });
  const body = h("div", { class: "body" });
  for (const f of sch.fields) {
    if (f.key === "updated_by" || f.key === "last_updated") continue;
    const v = rec[f.key];
    let el, wide = false;
    if (f.type === "boolean") {
      el = h("input", { type: "checkbox" }); el.checked = !!v;
      body.append(h("label", { class: "chk" }, el, f.label)); inputs[f.key] = el; continue;
    }
    if (f.type === "people") { el = h("textarea", { rows: Math.max(2, Math.min(8, (v || []).length + 1)), placeholder: "One name per line" }); el.value = (v || []).join("\n"); wide = true; }
    else if (f.type === "longtext") { el = h("textarea", { rows: f.key === "abstract" ? 6 : 3 }); el.value = v || ""; wide = true; }
    else if (f.type === "date") { el = h("input", { type: "date", value: v || "" }); }
    else if (f.type === "number") { el = h("input", { type: "number", step: "any", value: v ?? "" }); }
    else {
      const sugg = (sch.suggestions || {})[f.key];
      const listId = sugg ? `dl-${kind}-${f.key}` : null;
      el = h("input", { type: "text", value: v ?? "", list: listId });
      if (f.type === "link") {
        inputs[f.key] = el;
        body.append(h("label", { class: "f wide" }, f.label, h("div", { class: "linkrow" }, el,
          v && /^https?:\/\//.test(v) ? h("a", { href: v, target: "_blank", rel: "noopener noreferrer" }, "Open ↗") : null)));
        continue;
      }
      if (sugg) body.append(h("datalist", { id: listId }, sugg.map((s) => h("option", { value: s }))));
    }
    inputs[f.key] = el;
    body.append(h("label", { class: "f" + (wide ? " wide" : "") }, f.label, el));
  }
  body.append(isNew ? h("div", { class: "f wide muted" }, "Save this record first, then you can attach files to it.") : attachments(kind, rec));
  const close = () => { scrim.remove(); drawer.remove(); document.removeEventListener("keydown", esc); };
  const esc = (e) => e.key === "Escape" && close();
  document.addEventListener("keydown", esc);
  const save = async () => {
    err.textContent = "";
    const data = {};
    for (const [k, el] of Object.entries(inputs)) {
      const t = typeOf(kind, k);
      data[k] = t === "boolean" ? el.checked : t === "people" ? el.value.split("\n").map((s) => s.trim()).filter(Boolean) : el.value;
    }
    try {
      if (isNew) await api(`/api/records/${kind}`, { method: "POST", body: data });
      else {
        data._updated_at = rec._updated_at;
        const r = await api(`/api/records/${kind}/${rec.id}`, { method: "PUT", body: data });
        if (!r.changed.length) { close(); return toast("No changes"); }
      }
      await load(kind, true); close(); toast("Saved"); render();
    } catch (x) { err.textContent = x.message; }
  };
  const del = async () => {
    if (!confirmBox.hidden) {
      try { await api(`/api/records/${kind}/${rec.id}`, { method: "DELETE" }); await load(kind, true); close(); toast("Deleted. You can restore it from the Activity log."); render(); }
      catch (x) { err.textContent = x.message; }
    } else { confirmBox.hidden = false; delBtn.textContent = "Yes, delete"; }
  };
  const confirmBox = h("span", { hidden: true, style: "color:var(--bad);font-size:13px" }, "Delete this record?");
  const delBtn = isNew ? null : h("button", { class: "btn danger", onclick: del }, "Delete");
  const canSummarize = !isNew && ["student", "faculty", "schedule"].includes(kind) && rec[sch.title_key];
  const aiBox = h("div", { class: "aibox wide", hidden: true, "aria-live": "polite" });
  body.prepend(aiBox);
  const sumBtn = canSummarize ? h("button", {
    class: "btn", onclick: async () => {
      sumBtn.disabled = true; aiBox.hidden = false;
      const out = h("div", { class: "atext" }, h("span", { class: "muted" }, "Thinking… (the first answer can take a minute on a slow computer)"));
      aiBox.replaceChildren(h("div", { class: "ahead" }, "AI summary · runs on this computer"), out);
      let text = "";
      try {
        await streamAI(`/api/ai/summarize/${kind}/${rec.id}`, {}, () => {}, (t) => { text += t; out.replaceChildren(...formatAnswer(text, [])); });
        if (!text) out.textContent = "No answer came back.";
      } catch (x) { out.replaceChildren(h("span", { class: "err" }, x.message)); }
      sumBtn.disabled = false;
    },
  }, "✦ Summarize with AI") : null;
  const scrim = h("div", { class: "scrim", onclick: close });
  const drawer = h("div", { class: "drawer", role: "dialog", "aria-modal": "true", "aria-label": "Record" },
    h("header", {}, h("div", {},
      h("h3", {}, isNew ? `New ${sch.label.toLowerCase()} record` : show(rec[sch.title_key]) || "(untitled)"),
      !isNew && rec._updated_at ? h("small", {}, `Last saved ${rec._updated_at}${rec._updated_by && rec._updated_by !== "import" ? " by " + rec._updated_by : " (from spreadsheet)"}`) : null),
      h("button", { class: "btn small", onclick: close, "aria-label": "Close" }, "✕")),
    body,
    h("footer", {}, delBtn, confirmBox, sumBtn, h("span", { class: "sp" }), err,
      h("button", { class: "btn", onclick: close }, "Cancel"),
      h("button", { class: "btn primary", onclick: save }, isNew ? "Add" : "Save changes")));
  document.body.append(scrim, drawer);
  (Object.values(inputs)[0] || drawer).focus();
}

// ---------- data quality ----------
async function qualityView(main) {
  const q = await api("/api/quality");
  put(main, h("div", { class: "head" }, h("div", {}, h("h2", {}, "Data quality"),
    h("p", {}, "What's missing, so the records can be completed. Click a record to fill it in."))));
  if (q.shared_ids.length) put(main, h("div", { class: "note" },
    "Research IDs are shared by many records in the original sheet (",
    q.shared_ids.map((s) => `${s.id} ×${s.count}`).join(", "),
    "). The platform gives every record its own internal ID, so this is safe here, but the IDs can't be used to tell studies apart."));
  const grid = h("div", { class: "grid2" });
  for (const kind of ["student", "faculty"]) {
    const d = q[kind];
    const recs = await load(kind);
    grid.append(bars(`${S.schema[kind].label}: missing fields (of ${d.total})`, d.fields.map((f) => ({ label: f.label, count: f.missing }))));
    grid.append(h("section", { class: "card" }, h("h3", {}, `${S.schema[kind].label}: least complete first`),
      h("div", { style: "max-height:380px;overflow:auto" }, d.items.slice(0, 60).map((i) =>
        h("div", { class: "qitem", tabindex: 0, onclick: () => openRecord(kind, recs.find((r) => r.id === i.id)) },
          h("div", {}, h("div", { class: "t" }, i.title), h("div", { class: "m" }, i.who)),
          h("span", { class: "pill warn", title: i.missing.join(", ") }, `${i.missing.length} missing`))))));
  }
  put(main, grid);
}

// ---------- activity log ----------
async function auditView(main) {
  const rows = await api("/api/audit");
  const tbody = h("tbody", {}, rows.map((r) => h("tr", { style: "cursor:default" },
    h("td", { style: "white-space:nowrap" }, r.ts), h("td", {}, r.username), h("td", {}, r.action),
    h("td", {}, r.summary || ""),
    h("td", {}, r.can_restore ? h("button", {
      class: "btn small", onclick: async () => { await api(`/api/restore/${r.id}`, { method: "POST" }); S.cache = {}; toast("Restored"); render(); },
    }, "Restore") : ""))));
  put(main, h("div", { class: "head" }, h("div", {}, h("h2", {}, "Activity log"), h("p", {}, "Every sign-in, edit, delete and export. Latest 200."))),
    h("div", { class: "tablewrap" }, h("table", {}, h("thead", {}, h("tr", {}, ["When", "User", "Action", "Details", ""].map((c) => h("th", { scope: "col", style: "cursor:default" }, c)))), tbody)));
}

// ---------- local AI ----------
async function streamAI(path, body, onSources, onText, onClarify) {
  const res = await fetch(path, { method: "POST", credentials: "same-origin",
    headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
  if (res.status === 401) { S.user = null; render(); throw new Error("Signed out"); }
  if (!res.ok) { const d = await res.json().catch(() => ({})); throw new Error(d.error || `Error ${res.status}`); }
  const reader = res.body.getReader(), dec = new TextDecoder();
  let buf = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += dec.decode(value, { stream: true });
    let i;
    while ((i = buf.indexOf("\n")) >= 0) {
      const line = buf.slice(0, i); buf = buf.slice(i + 1);
      if (!line.trim()) continue;
      const d = JSON.parse(line);
      if (d.sources) onSources(d.sources);
      if (d.t) onText(d.t);
      if (d.clarify && onClarify) onClarify(d.clarify);
      if (d.error) throw new Error(d.error);
    }
  }
}

// Plain-text answer with **bold**, bullet lines and clickable [n] citations.
function formatAnswer(text, sources) {
  const parts = [];
  text.split(/(\[\d+\]|\*\*[^*]+\*\*)/g).forEach((p) => {
    const m = p.match(/^\[(\d+)\]$/);
    if (m && sources[m[1] - 1]) {
      const s = sources[m[1] - 1];
      parts.push(h("button", { class: "cite", title: s.title, onclick: () => openSource(s) }, m[1]));
    } else if (/^\*\*[^*]+\*\*$/.test(p)) parts.push(h("b", {}, p.slice(2, -2)));
    else if (p) parts.push(p.replace(/^[ \t]*[*-][ \t]+/gm, "• "));
  });
  return parts;
}
async function openSource(s) {
  const recs = await load(s.kind);
  const r = recs.find((x) => x.id === s.id);
  if (r) openRecord(s.kind, r); else toast("That record no longer exists");
}

const SUGGESTED = [
  "What is the student research mostly about?",
  "Which studies are about emergency response or disaster preparedness?",
  "List the forensic science research and what each one is about.",
  "Which studies did Dr. Nica Togana advise?",
  "What faculty research is completed?",
];

async function aiView(main) {
  S.chat ||= [];
  const st = await api("/api/ai/status");
  const statusPill = h("span", { class: "pill" + (st.ok ? " ok" : " warn") }, st.ok ? `Ready · ${st.model}` : "Not ready");
  const modelSel = st.models && st.models.length ? h("select", {
    "aria-label": "AI model", style: "width:auto", onchange: async (e) => { await api("/api/ai/model", { method: "POST", body: { model: e.target.value } }); render(); },
  }, st.models.map((m) => h("option", { value: m, selected: m === st.model || m === st.model + ":latest" }, m))) : null;
  if (modelSel && !st.models.some((m) => m === st.model || m === st.model + ":latest")) modelSel.prepend(h("option", { value: "", selected: true, disabled: true }, "Choose a model"));

  const log = h("div", { class: "chat" });
  const input = h("textarea", { rows: 2, placeholder: "Ask about the research… (Enter to send, Shift+Enter for a new line)", "aria-label": "Question" });
  const send = h("button", { class: "btn primary" }, "Ask");
  const drawTurn = (turn) => {
    const ans = h("div", { class: "atext" });
    const src = h("div", { class: "srcs" });
    const paint = () => {
      ans.replaceChildren(...(turn.error ? [h("span", { class: "err" }, turn.error)]
        : turn.clarify ? [h("div", {}, turn.clarify.text), h("div", { class: "chips" }, turn.clarify.options.map((o, i) =>
            h("button", { class: "btn small", onclick: () => ask(o) }, turn.clarify.labels[i] || o)))]
        : turn.answer ? formatAnswer(turn.answer, turn.sources || [])
        : [h("span", { class: "muted" }, "Thinking… (the first answer can take a minute on a slow computer)")]));
      const all = turn.sources || [];
      const shown = turn.showAll ? all : all.slice(0, 6);
      src.replaceChildren(...(all.length ? [h("div", { class: "ahead" }, `Records used (${all.length})`),
        ...shown.map((s, i) => h("button", { class: "src", onclick: () => openSource(s) },
          h("span", { class: "cite" }, i + 1), h("span", {}, s.title), h("small", {}, ` · ${s.label}${s.who ? " · " + s.who : ""}`))),
        all.length > shown.length ? h("button", { class: "btn small", style: "justify-self:start;margin-top:4px",
          onclick: () => { turn.showAll = true; paint(); } }, `Show all ${all.length}`) : null].filter(Boolean) : []));
    };
    paint();
    log.append(h("div", { class: "turn" }, h("div", { class: "q" }, turn.q), h("div", { class: "a" }, ans, src)));
    return paint;
  };
  S.chat.forEach(drawTurn);
  const ask = async (q) => {
    q = (q || input.value).trim();
    if (!q || send.disabled) return;
    input.value = ""; send.disabled = true;
    const history = S.chat.slice(-2).flatMap((t) => [{ role: "user", content: t.q }, { role: "assistant", content: t.answer || "" }]);
    const turn = { q, answer: "", sources: [] };
    S.chat.push(turn);
    const paint = drawTurn(turn);
    log.lastChild.scrollIntoView({ block: "start", behavior: "smooth" });
    try {
      await streamAI("/api/ai/ask", { question: q, history }, (s) => { turn.sources = s; paint(); }, (t) => { turn.answer += t; paint(); },
        (c) => { turn.clarify = c; turn.answer = c.text; paint(); });
      if (!turn.answer) { turn.error = "No answer came back."; paint(); }
    } catch (x) { turn.error = x.message; paint(); }
    send.disabled = false; input.focus();
  };
  send.onclick = () => ask();
  input.onkeydown = (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); ask(); } };

  put(main, 
    h("div", { class: "head" }, h("div", {}, h("h2", {}, "Ask AI"),
      h("p", {}, "Answers come only from the records here. The AI runs on this computer; nothing is sent online.")),
      h("div", { style: "display:flex;gap:8px;align-items:center" }, statusPill, modelSel)),
    !st.ok ? h("div", { class: "note" }, st.error, " See “Setting up the AI” in README.md.") : null,
    h("div", { class: "note soft" }, "The AI can still make mistakes. Check the cited records before using an answer. Most records have no abstract yet, so answers about what a study found are limited to its title."),
    log,
    !S.chat.length ? h("div", { class: "chips" }, SUGGESTED.map((q) => h("button", { class: "chip", onclick: () => ask(q) }, q))) : null,
    h("div", { class: "askbar" }, input, h("div", { style: "display:flex;flex-direction:column;gap:6px" }, send,
      S.chat.length ? h("button", { class: "btn small", onclick: () => { S.chat = []; render(); } }, "Clear") : null)));
  input.focus();
}

// ---------- first-time setup, passwords, users ----------
function genPassword() {
  const abc = "abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789";
  const r = crypto.getRandomValues(new Uint32Array(12));
  return [...r].map((n) => abc[n % abc.length]).join("");
}
function modal(title, body, actions) {
  const close = () => { scrim.remove(); box.remove(); };
  const scrim = h("div", { class: "scrim", onclick: close });
  const box = h("div", { class: "modal", role: "dialog", "aria-modal": "true", "aria-label": title },
    h("h3", {}, title), body, h("div", { class: "mrow" }, actions(close)));
  document.body.append(scrim, box);
  (box.querySelector("input") || box).focus();
  return close;
}
function field(label, input) { return h("label", { class: "f" }, label, input); }

function setupView() {
  const err = h("div", { class: "err", role: "alert" });
  const name = h("input", { type: "text", autocomplete: "name", placeholder: "e.g. Robino Cawi" });
  const user = h("input", { type: "text", autocomplete: "username", placeholder: "e.g. rcawi" });
  const pw = h("input", { type: "password", autocomplete: "new-password" });
  const pw2 = h("input", { type: "password", autocomplete: "new-password" });
  const code = S.setup.needs_code ? h("input", { type: "text", autocomplete: "off", placeholder: "6 characters" }) : null;
  return h("div", { class: "login" },
    h("form", {
      onsubmit: async (e) => {
        e.preventDefault(); err.textContent = "";
        if (pw.value !== pw2.value) { err.textContent = "The two passwords don't match."; return; }
        try {
          S.user = await api("/api/setup", { method: "POST", body: { display_name: name.value, username: user.value, password: pw.value, code: code ? code.value : "" } });
          S.setup = { needs_setup: false }; S.schema = await api("/api/schema"); render();
        } catch (x) { err.textContent = x.message; }
      },
    },
      logo("logo login-logo"),
      h("h1", {}, "Welcome"),
      h("p", {}, "Create the first account. It will be the administrator and can add everyone else. This page closes once it's done."),
      field("Your name", name), field("Username", user),
      field("Password (at least 10 characters)", pw), field("Repeat password", pw2),
      code ? field("Setup code (shown in the window where the platform was started)", code) : null,
      err, h("button", { class: "btn primary", type: "submit" }, "Create account")));
}

// Shown when an administrator created your account or reset your password.
function passwordView() {
  const err = h("div", { class: "err", role: "alert" });
  const cur = h("input", { type: "password", autocomplete: "current-password" });
  const n1 = h("input", { type: "password", autocomplete: "new-password" });
  const n2 = h("input", { type: "password", autocomplete: "new-password" });
  return h("div", { class: "login" },
    h("form", {
      onsubmit: async (e) => {
        e.preventDefault(); err.textContent = "";
        if (n1.value !== n2.value) { err.textContent = "The two new passwords don't match."; return; }
        try {
          await api("/api/me/password", { method: "POST", body: { current: cur.value, new: n1.value } });
          S.user.must_change = false; S.schema = await api("/api/schema"); render(); toast("Password saved");
        } catch (x) { err.textContent = x.message; }
      },
    },
      logo("logo login-logo"),
      h("h1", {}, "Choose your own password"),
      h("p", {}, "You signed in with a temporary password. Pick one only you know (at least 10 characters)."),
      field("Temporary password", cur), field("New password", n1), field("Repeat new password", n2),
      err, h("button", { class: "btn primary", type: "submit" }, "Save and continue"),
      h("button", { class: "btn", type: "button", onclick: async () => { await api("/api/logout", { method: "POST" }); S.user = null; resetState(); S.setup = await api("/api/setup"); render(); } }, "Sign out")));
}

function changePasswordModal() {
  const err = h("div", { class: "err", role: "alert" });
  const cur = h("input", { type: "password", autocomplete: "current-password" });
  const n1 = h("input", { type: "password", autocomplete: "new-password" });
  const n2 = h("input", { type: "password", autocomplete: "new-password" });
  modal("Change your password", h("div", { class: "mform" }, field("Current password", cur), field("New password (10+ characters)", n1), field("Repeat new password", n2), err),
    (close) => [h("button", { class: "btn", onclick: close }, "Cancel"), h("button", { class: "btn primary", onclick: async () => {
      err.textContent = "";
      if (n1.value !== n2.value) { err.textContent = "The two new passwords don't match."; return; }
      try { await api("/api/me/password", { method: "POST", body: { current: cur.value, new: n1.value } }); close(); toast("Password changed"); }
      catch (x) { err.textContent = x.message; }
    } }, "Save")]);
}

async function usersView(main) {
  const users = await api("/api/users");
  const signups = await api("/api/signups");
  S.user.pending = signups.length;
  const err = h("div", { class: "err", role: "alert" });
  const uName = h("input", { type: "text", placeholder: "Name shown on screen" });
  const uUser = h("input", { type: "text", placeholder: "username", autocomplete: "off" });
  const uPw = h("input", { type: "text", value: genPassword(), autocomplete: "off" });
  const uAdmin = h("input", { type: "checkbox" });
  const add = async () => {
    err.textContent = "";
    try {
      await api("/api/users", { method: "POST", body: { username: uUser.value, display_name: uName.value, password: uPw.value, role: uAdmin.checked ? "admin" : "user" } });
      S.notice = { user: uUser.value.trim().toLowerCase(), pw: uPw.value }; render();
    } catch (x) { err.textContent = x.message; }
  };
  const rows = users.map((u) => {
    const isMe = u.username === S.user.user;
    let armed = false;
    const rm = h("button", { class: "btn small danger", disabled: isMe, title: isMe ? "You can't remove yourself" : "", onclick: async (e) => {
      if (!armed) { armed = true; e.target.textContent = "Click again to remove"; setTimeout(() => { armed = false; e.target.textContent = "Remove"; }, 3000); return; }
      try { await api(`/api/users/${u.username}`, { method: "DELETE" }); toast("Removed"); render(); } catch (x) { toast(x.message); }
    } }, "Remove");
    return h("tr", { style: "cursor:default" },
      h("td", {}, h("b", {}, u.username), isMe ? " (you)" : ""), h("td", {}, u.display_name || ""),
      h("td", {}, h("span", { class: "pill" + (u.role === "admin" ? " ok" : "") }, u.role === "admin" ? "Administrator" : "Member")),
      h("td", {}, u.must_change ? h("span", { class: "pill warn" }, "Hasn't set own password") : ""),
      h("td", {}, h("div", { style: "display:flex;gap:6px;flex-wrap:wrap" },
        h("button", { class: "btn small", onclick: () => {
          const pw = h("input", { type: "text", value: genPassword(), autocomplete: "off" }); const e2 = h("div", { class: "err" });
          modal(`Reset password for ${u.username}`, h("div", { class: "mform" }, h("p", { class: "muted", style: "margin:0" }, "Give them this temporary password. They'll choose their own when they sign in."), field("Temporary password", pw), e2),
            (close) => [h("button", { class: "btn", onclick: close }, "Cancel"), h("button", { class: "btn primary", onclick: async () => {
              try { await api(`/api/users/${u.username}`, { method: "PUT", body: { password: pw.value } }); close(); S.notice = { user: u.username, pw: pw.value }; render(); } catch (x) { e2.textContent = x.message; }
            } }, "Reset")]);
        } }, "Reset password"),
        h("button", { class: "btn small", onclick: async () => {
          try { await api(`/api/users/${u.username}`, { method: "PUT", body: { role: u.role === "admin" ? "user" : "admin" } }); render(); } catch (x) { toast(x.message); }
        } }, u.role === "admin" ? "Make member" : "Make admin"), rm)));
  });
  const notice = S.notice; S.notice = null;
  put(main,
    h("div", { class: "head" }, h("div", {}, h("h2", {}, "Users"), h("p", {}, "Only people listed here can sign in. Administrators can add and remove users."))),
    notice ? h("div", { class: "note ok" }, h("b", {}, "Give this to ", notice.user, ": "), "username ", h("code", {}, notice.user), ", temporary password ", h("code", {}, notice.pw),
      ". It won't be shown again. They'll be asked to choose their own at first sign-in.") : null,
    signups.length ? h("section", { class: "card", style: "margin-bottom:16px" }, h("h3", {}, "Waiting for approval (", signups.length, ")"),
      signups.map((g) => h("div", { class: "reqrow" },
        h("span", {}, h("b", {}, g.display_name || g.username), " · ", g.username, h("span", { class: "muted" }, " · ", (g.requested_at || "").slice(0, 16).replace("T", " "))),
        h("span", { style: "display:flex;gap:6px" },
          h("button", { class: "btn small primary", onclick: async () => { try { await api(`/api/signups/${g.username}/approve`, { method: "POST" }); toast("Approved"); render(); } catch (x) { toast(x.message); } } }, "Approve"),
          h("button", { class: "btn small danger", onclick: async () => { try { await api(`/api/signups/${g.username}/reject`, { method: "POST" }); toast("Rejected"); render(); } catch (x) { toast(x.message); } } }, "Reject"))))) : null,
    h("div", { class: "tablewrap" }, h("table", {}, h("thead", {}, h("tr", {}, ["Username", "Name", "Role", "", ""].map((c) => h("th", { scope: "col", style: "cursor:default" }, c)))), h("tbody", {}, rows))),
    h("section", { class: "card", style: "margin-top:16px;max-width:640px" }, h("h3", {}, "Add a user"),
      h("div", { class: "mform" }, field("Name", uName), field("Username", uUser), field("Temporary password (they must change it at first sign-in)", uPw),
        h("label", { class: "chk", style: "padding-top:0" }, uAdmin, "Make this person an administrator"),
        err, h("div", {}, h("button", { class: "btn primary", onclick: add }, "Add user")))));
}

boot().catch((e) => { document.getElementById("app").textContent = "Could not start: " + e.message; });
