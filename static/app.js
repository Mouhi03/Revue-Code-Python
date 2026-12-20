"use strict";
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

const SAMPLE = [
  "import os", "", "def f(l):", "    r = []", "    unused = 42", "    for i in range(len(l)):",
  "        r.append(l[i] * 2)", "    return r", "", "age = input('Age ? ')",
  "if age >= 18:", "    print('adulte')", "print(total)", "",
].join("\n");

const state = { file: null, tab: "text", result: null, modelsTimer: null };

/* ---------- safe mini-markdown (input is escaped first) ---------- */
function md(text) {
  const inline = (t) => esc(t)
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/\*([^*]+)\*/g, "<em>$1</em>");
  let html = "", list = false;
  for (const raw of String(text || "").split("\n")) {
    const line = raw.trim();
    if (/^[-*] /.test(line)) {
      if (!list) { html += "<ul>"; list = true; }
      html += `<li>${inline(line.slice(2))}</li>`;
    } else {
      if (list) { html += "</ul>"; list = false; }
      if (line) html += `<p>${inline(line)}</p>`;
    }
  }
  return html + (list ? "</ul>" : "");
}

/* ---------- input handling ---------- */
function setTab(tab) {
  state.tab = tab;
  document.querySelectorAll("[data-input-tab]").forEach((b) => b.classList.toggle("active", b.dataset.inputTab === tab));
  $("#pane-text").hidden = tab !== "text";
  $("#pane-file").hidden = tab !== "file";
}
function setFile(file) {
  state.file = file;
  $("#file-chip").hidden = !file;
  $("#drop").hidden = !!file;
  $("#file-name").textContent = file ? `${file.name} (${Math.ceil(file.size / 1024)} Ko)` : "";
}
function updateCounter() {
  const v = $("#code").value;
  $("#counter").textContent = v ? `${v.split("\n").length} lignes` : "";
}

document.querySelectorAll("[data-input-tab]").forEach((b) => b.addEventListener("click", () => setTab(b.dataset.inputTab)));
$("#code").addEventListener("input", updateCounter);
$("#code").addEventListener("keydown", (e) => {
  if (e.key === "Tab") {
    e.preventDefault();
    const t = e.target, s = t.selectionStart;
    t.value = t.value.slice(0, s) + "    " + t.value.slice(t.selectionEnd);
    t.selectionStart = t.selectionEnd = s + 4;
  }
  if ((e.ctrlKey || e.metaKey) && e.key === "Enter") analyze();
});
$("#file").addEventListener("change", (e) => { if (e.target.files[0]) setFile(e.target.files[0]); });
$("#file-clear").addEventListener("click", () => { $("#file").value = ""; setFile(null); });
const drop = $("#drop");
["dragenter", "dragover"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.add("over"); }));
["dragleave", "drop"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.remove("over"); }));
drop.addEventListener("drop", (e) => { if (e.dataTransfer.files[0]) setFile(e.dataTransfer.files[0]); });
$("#sample").addEventListener("click", () => { setTab("text"); $("#code").value = SAMPLE; updateCounter(); });
$("#clear").addEventListener("click", () => {
  $("#code").value = ""; setFile(null); $("#file").value = ""; updateCounter();
  $("#results").hidden = true; $("#error").hidden = true;
});

/* ---------- engine settings ---------- */
function level() { return document.querySelector('input[name="level"]:checked').value; }

<<<<<<< HEAD
const KEY_PREFIXES = [["sk-ant-", "anthropic"], ["sk-or-", "openrouter"], ["xai-", "xai"], ["gsk_", "groq"], ["AIza", "gemini"], ["sk-", "openai"]];
const detectProvider = (k) => (KEY_PREFIXES.find(([p]) => k.startsWith(p)) || [])[1] || "";
state.providers = {};

function currentProvider() {
  const sel = $("#provider").value, key = $("#api-key").value.trim();
  return sel === "auto" ? (key ? detectProvider(key) || "?" : "ollama") : sel;
}

function saveSettings() {
  try {
    localStorage.setItem("pm_provider", $("#provider").value);
    localStorage.setItem("pm_base_url", $("#base-url").value);
    localStorage.setItem("pm_model_" + $("#provider").value, $("#model").value);
    sessionStorage.setItem("pm_key", $("#api-key").value);   // cleared when the tab closes
  } catch { /* storage unavailable */ }
}
function loadSettings() {
  try {
    $("#provider").value = localStorage.getItem("pm_provider") || "auto";
    $("#base-url").value = localStorage.getItem("pm_base_url") || "";
    $("#api-key").value = sessionStorage.getItem("pm_key") || "";
    $("#model").value = localStorage.getItem("pm_model_" + $("#provider").value) || "";
  } catch { /* ignore */ }
}

async function refreshEngine() {
  const useAI = $("#use-ai").checked, key = $("#api-key").value.trim();
  const prov = currentProvider(), sel = $("#provider").value;
  const st = $("#engine-status"), info = state.providers[prov];
  const localOnly = prov === "ollama" || (!key && sel !== "custom");
  ["provider", "api-key", "model", "base-url", "load-models"].forEach((id) => { $("#" + id).disabled = !useAI; });
  $("#cloud-box").hidden = !useAI || sel === "ollama";
  $("#ollama-box").hidden = !useAI || !localOnly;
  $("#base-url-row").hidden = sel !== "custom";
  $("#model").placeholder = info && info.model ? `par défaut : ${info.model}` : "nom du modèle";
  $("#key-hint").textContent = sel === "custom" ? "Clé facultative pour un serveur local (LM Studio, vLLM...)."
    : info && info.hint ? `Format attendu : ${info.hint}` : "Laissez vide pour utiliser Ollama en local.";
  st.className = "status";
  if (!useAI) { st.textContent = "Analyse statique uniquement (ast + Ruff), sans IA."; return; }
  if (prov === "?") { st.className = "status warn"; st.textContent = "Clé non reconnue : choisissez le fournisseur dans la liste."; return; }
  if (!localOnly) {
    const name = info ? info.label : prov;
    st.textContent = `Moteur : ${name}. Le code est envoyé à ce service externe ; les secrets détectés sont masqués.`;
    return;
  }
=======
async function refreshEngine() {
  const useAI = $("#use-ai").checked, key = $("#api-key").value.trim();
  const box = $("#ollama-box"), st = $("#engine-status");
  $("#api-key").disabled = !useAI;
  box.hidden = !useAI || !!key;
  st.className = "status";
  if (!useAI) { st.textContent = "Analyse statique uniquement (ast + Ruff), sans IA."; return; }
  if (key) { st.textContent = "Moteur : Claude (API). Le code est envoyé à un service externe ; les secrets détectés sont masqués."; return; }
>>>>>>> bf30ece17a6c925cff7460db5955648fccf211a8
  st.textContent = "Recherche d'Ollama...";
  try {
    const r = await fetch(`/api/ollama/models?host=${encodeURIComponent($("#ollama-host").value)}`);
    const d = await r.json();
<<<<<<< HEAD
    const osel = $("#ollama-model"), prev = osel.value;
    if (d.reachable && d.models.length) {
      osel.innerHTML = d.models.map((m) => `<option>${esc(m)}</option>`).join("");
      if (d.models.includes(prev)) osel.value = prev;
      st.textContent = "Ollama local détecté. Le code reste sur votre machine.";
    } else if (d.reachable) {
      st.className = "status warn"; st.textContent = "Ollama tourne mais aucun modèle n'est installé : ollama pull llama3.2";
    } else {
      st.className = "status warn"; st.textContent = "Aucune clé et Ollama injoignable : analyse locale sans IA. Collez une clé API ou lancez : ollama serve";
    }
  } catch { st.className = "status err"; st.textContent = "Impossible de contacter le serveur PyMentor."; }
}

async function loadModels() {
  const btn = $("#load-models"), st = $("#engine-status");
  const fd = new FormData();
  fd.append("provider", $("#provider").value); fd.append("api_key", $("#api-key").value.trim()); fd.append("base_url", $("#base-url").value);
  btn.disabled = true; st.className = "status"; st.textContent = "Chargement des modèles...";
  try {
    const d = await (await fetch("/api/models", { method: "POST", body: fd })).json();
    if (d.error) { st.className = "status warn"; st.textContent = d.error; }
    else {
      $("#model-list").innerHTML = d.models.map((m) => `<option value="${esc(m)}"></option>`).join("");
      st.textContent = `${d.models.length} modèle(s) disponible(s) : cliquez dans le champ Modèle pour choisir.`;
    }
  } catch { st.className = "status err"; st.textContent = "Impossible de contacter le serveur PyMentor."; }
  finally { btn.disabled = false; }
}

$("#use-ai").addEventListener("input", refreshEngine);
$("#api-key").addEventListener("input", () => { saveSettings(); refreshEngine(); });
$("#provider").addEventListener("input", () => {
  try { $("#model").value = localStorage.getItem("pm_model_" + $("#provider").value) || ""; } catch { $("#model").value = ""; }
  saveSettings(); refreshEngine();
});
$("#model").addEventListener("input", saveSettings);
$("#base-url").addEventListener("input", saveSettings);
$("#load-models").addEventListener("click", loadModels);
=======
    const sel = $("#ollama-model"), prev = sel.value;
    if (d.reachable && d.models.length) {
      sel.innerHTML = d.models.map((m) => `<option>${esc(m)}</option>`).join("");
      if (d.models.includes(prev)) sel.value = prev;
      st.textContent = "Clé vide : Ollama local détecté. Le code reste sur votre machine.";
    } else if (d.reachable) {
      st.className = "status warn"; st.textContent = "Ollama tourne mais aucun modèle n'est installé : ollama pull llama3.2";
    } else {
      st.className = "status warn"; st.textContent = "Clé vide et Ollama injoignable : analyse locale sans IA. Lancez : ollama serve";
    }
  } catch { st.className = "status err"; st.textContent = "Impossible de contacter le serveur PyMentor."; }
}
["use-ai", "api-key"].forEach((id) => $("#" + id).addEventListener("input", refreshEngine));
>>>>>>> bf30ece17a6c925cff7460db5955648fccf211a8
$("#ollama-host").addEventListener("input", () => { clearTimeout(state.modelsTimer); state.modelsTimer = setTimeout(refreshEngine, 500); });

/* ---------- analysis ---------- */
async function analyze() {
  const fd = new FormData();
  if (state.tab === "file" && state.file) fd.append("file", state.file);
  else fd.append("code", $("#code").value);
  fd.append("level", level());
  fd.append("use_ai", $("#use-ai").checked ? "true" : "false");
  fd.append("api_key", $("#api-key").value.trim());
<<<<<<< HEAD
  fd.append("provider", $("#provider").value);
  fd.append("model", $("#model").value.trim());
  fd.append("base_url", $("#base-url").value.trim());
=======
>>>>>>> bf30ece17a6c925cff7460db5955648fccf211a8
  fd.append("ollama_host", $("#ollama-host").value);
  fd.append("ollama_model", $("#ollama-model").value);

  $("#error").hidden = true; $("#results").hidden = true; $("#loading").hidden = false;
  $("#analyze").disabled = true;
  $("#loading-text").textContent = $("#use-ai").checked ? "Analyse et génération des explications..." : "Analyse en cours...";
  try {
    const resp = await fetch("/api/review", { method: "POST", body: fd });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.error || "Erreur inattendue.");
    state.result = data;
    render(data);
  } catch (e) {
    $("#error").textContent = e.message; $("#error").hidden = false;
  } finally {
    $("#loading").hidden = true; $("#analyze").disabled = false;
  }
}
$("#analyze").addEventListener("click", analyze);

/* ---------- rendering ---------- */
const kpi = (l, v, c = "") => `<div class="kpi"><div class="l">${l}</div><div class="v ${c}">${esc(v)}</div></div>`;
const sec = (n, t, extra = "") => `<div class="sec"><span class="n">${n}</span>${t}${extra}</div>`;
const SEV = { critique: "Critique", avertissement: "Avertissement", suggestion: "Suggestion" };

function diffHtml(diff) {
  return diff.split("\n").map((l) => {
    const c = l.startsWith("+++") || l.startsWith("---") ? "head" : l.startsWith("@@") ? "hunk"
      : l.startsWith("+") ? "add" : l.startsWith("-") ? "del" : "";
    return `<span class="diff-line ${c}">${esc(l) || " "}</span>`;
  }).join("");
}

function render(r) {
  const crit = r.issues.filter((i) => i.severity === "critique").length;
  const counts = { critique: 0, avertissement: 0, suggestion: 0 };
  r.issues.forEach((i) => counts[i.severity]++);
  let h = (r.notes || []).map((n) => `<div class="alert info">${esc(n)}</div>`).join("");
  if (r.secrets_masked) h += `<div class="alert warn">Des secrets potentiels ont été détectés et masqués avant l'envoi à l'IA.</div>`;
  h += `<div class="kpis">${kpi("Score de qualité", r.score + "/100")}${kpi("Note", r.grade, "g-" + r.grade)}` +
       `${kpi("Problèmes", r.issues.length)}${kpi("Critiques", crit, crit ? "g-E" : "")}</div>`;
  h += `<p class="engine-line">Moteur d'explication <span class="pill">${esc(r.engine)}</span></p>`;

  h += sec("01", "Résumé du programme") + `<div class="prose">${md(r.summary)}</div>`;
  h += sec("02", "Explication du fonctionnement") + `<div class="prose">${md(r.explanation) || "<p>-</p>"}</div>`;

  const chips = Object.keys(SEV).map((k) => `<button class="chip on" data-filter="${k}">${SEV[k]} ${counts[k]}</button>`).join("");
  h += sec("03", "Erreurs et problèmes potentiels", `<span class="push">${chips}</span>`);
  h += r.issues.length ? `<div id="issues">` + r.issues.map((i) =>
    `<div class="issue ${i.severity}" data-sev="${i.severity}"><span class="badge ${i.severity}">${SEV[i.severity].toUpperCase()}</span>` +
    `<div><div>${esc(i.message)}</div><div class="meta">Ligne ${i.line} · ${esc(i.rule)} · ${esc(i.source)}</div></div></div>`).join("") + `</div>`
    : `<div class="alert ok">Aucun problème détecté.</div>`;

  h += sec("04", "Suggestions et justifications");
  h += r.recommendations.length ? r.recommendations.map((x) =>
    `<details class="rec"><summary><span class="ln">L${esc(x.line ?? "?")}</span>${esc(x.problem)}</summary><div class="rec-body"><dl>` +
    `<dt>Raison</dt><dd>${esc(x.reason)}</dd><dt>Bénéfice</dt><dd>${esc(x.benefit)}</dd>` +
    `<dt>Précautions</dt><dd>${esc(x.caution)}</dd></dl></div></details>`).join("") : `<p class="hint">Aucune suggestion.</p>`;

  h += sec("05", "Code amélioré", r.improved_code ? `<span class="push"><button class="chip" data-copy>Copier</button></span>` : "");
  if (r.improved_code) {
    h += r.improved_ok
      ? `<div class="alert ok">Version vérifiée : syntaxe valide, aucune erreur critique Ruff.</div>`
      : `<div class="alert warn">Cette version n'a pas passé les contrôles : relisez-la avec soin.</div>`;
    h += `<div class="prose">${md(r.changes)}</div>`;
    h += `<div class="subtabs"><button class="chip on" data-sub="diff">Diff</button><button class="chip" data-sub="full">Code complet</button></div>`;
    h += `<pre class="code" id="sub-diff">${diffHtml(r.diff)}</pre><pre class="code" id="sub-full" hidden>${esc(r.improved_code)}</pre>`;
  } else {
    h += `<p class="hint">Aucune version améliorée disponible.</p>`;
  }
  h += `<button class="btn download" data-download>Télécharger le rapport (Markdown)</button>`;
  const box = $("#results");
  box.innerHTML = h; box.hidden = false;
  box.scrollIntoView({ behavior: "smooth", block: "start" });
}

$("#results").addEventListener("click", (e) => {
  const t = e.target.closest("button");
  if (!t) return;
  if (t.dataset.filter) {
    t.classList.toggle("on");
    const on = [...document.querySelectorAll("[data-filter].on")].map((b) => b.dataset.filter);
    document.querySelectorAll("#issues .issue").forEach((el) => { el.hidden = !on.includes(el.dataset.sev); });
  } else if (t.dataset.sub) {
    document.querySelectorAll("[data-sub]").forEach((b) => b.classList.toggle("on", b === t));
    $("#sub-diff").hidden = t.dataset.sub !== "diff"; $("#sub-full").hidden = t.dataset.sub !== "full";
  } else if (t.dataset.copy !== undefined) {
    navigator.clipboard.writeText(state.result.improved_code).then(() => {
      t.textContent = "Copié"; setTimeout(() => (t.textContent = "Copier"), 1500);
    });
  } else if (t.dataset.download !== undefined) {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([state.result.report_md], { type: "text/markdown" }));
    a.download = "rapport_revue.md"; a.click(); URL.revokeObjectURL(a.href);
  }
});

/* ---------- init ---------- */
<<<<<<< HEAD
loadSettings();
fetch("/api/status").then((r) => r.json()).then((s) => {
  $("#ruff-status").hidden = s.ruff; state.providers = s.providers || {}; refreshEngine();
}).catch(() => {});
=======
fetch("/api/status").then((r) => r.json()).then((s) => { $("#ruff-status").hidden = s.ruff; }).catch(() => {});
>>>>>>> bf30ece17a6c925cff7460db5955648fccf211a8
refreshEngine();
