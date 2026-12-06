const state = {
  skills: [],
  resources: [],
  llms: [],
  jobs: [],
  settings: null,
  wikiPages: [],
  currentWiki: "Home",
};

const VIEW_META = {
  dashboard: ["Dashboard", "ResumeRx K2 Resource Discovery & Strict Eligibility Engine"],
  skills: ["Skills & Feed", "Manage K1 skill taxonomy, core concepts, and trigger crawls"],
  resources: ["Resources Explorer", "Inspect concept coverage, eligibility gates, and approve K2 resources"],
  llms: ["LLM Providers", "Connect cloud APIs (OpenAI, Gemini, Claude) or local models (Ollama, LM Studio)"],
  settings: ["Settings & Platforms", "Tune concept-coverage thresholds, ranking weights, and platform adapters"],
  wiki: ["Documentation Wiki", "Technical reference and operations manual"],
};

async function api(path, options = {}) {
  const res = await fetch(path, options);
  if (!res.ok) {
    let msg = `HTTP ${res.status}`;
    try {
      const err = await res.json();
      msg = err.detail || err.error || msg;
    } catch {}
    throw new Error(msg);
  }
  return res.json();
}

function toast(msg) {
  const el = document.getElementById("snackbar");
  el.textContent = msg;
  el.classList.add("show");
  setTimeout(() => el.classList.remove("show"), 3200);
}

function esc(str) {
  return String(str ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

// Navigation
document.querySelectorAll(".rail-btn").forEach((btn) => {
  btn.addEventListener("click", () => switchView(btn.dataset.view));
});

function switchView(view) {
  document.querySelectorAll(".rail-btn").forEach((b) => b.classList.toggle("active", b.dataset.view === view));
  document.querySelectorAll(".view").forEach((v) => v.classList.toggle("active", v.id === `view-${view}`));
  const [title, sub] = VIEW_META[view] || ["Resource Seeker", ""];
  document.getElementById("view-title").textContent = title;
  document.getElementById("view-subtitle").textContent = sub;
  if (view === "wiki" && state.wikiPages.length === 0) loadWikiList();
}

// Theme
function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
  localStorage.setItem("resource_seeker_theme", theme);
  document.getElementById("theme-icon").textContent = theme === "dark" ? "light_mode" : "dark_mode";
}

applyTheme(document.documentElement.dataset.theme || localStorage.getItem("resource_seeker_theme") || "light");

document.getElementById("theme-toggle").addEventListener("click", () => {
  const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  applyTheme(next);
});

// Refresh all
async function refreshAll() {
  try {
    const [stats, skills, llms, jobs, settings] = await Promise.all([
      api("/api/stats"),
      api("/api/skills"),
      api("/api/llm-providers"),
      api("/api/jobs"),
      api("/api/settings"),
    ]);
    state.skills = skills;
    state.llms = llms;
    state.jobs = jobs;
    state.settings = settings;
    renderDashboard(stats, jobs);
    renderSkills(skills);
    renderLLMs(llms);
    renderSettings(settings);
    populateSkillFilter(skills);
    await loadResources();
  } catch (err) {
    toast(err.message);
  }
}

function renderDashboard(stats, jobs) {
  const kpiEl = document.getElementById("kpi-grid");
  kpiEl.innerHTML = `
    <div class="kpi-card"><div class="kpi-label">Skills Covered</div><div class="kpi-val">${stats.skills_with_resources} / ${stats.total_skills}</div><div class="kpi-sub">${stats.skills_missing_resources} missing resources</div></div>
    <div class="kpi-card"><div class="kpi-label">Eligible Resources</div><div class="kpi-val">${stats.total_eligible_resources}</div><div class="kpi-sub">Passed strict concept gate</div></div>
    <div class="kpi-card"><div class="kpi-label">Top Picks (#1)</div><div class="kpi-val">${stats.top_picks}</div><div class="kpi-sub">Highest-ranked per skill</div></div>
    <div class="kpi-card"><div class="kpi-label">Human Approved (K2)</div><div class="kpi-val">${stats.approved_resources}</div><div class="kpi-sub">Ready for ResumeRx export</div></div>
    <div class="kpi-card"><div class="kpi-label">Filtered Out</div><div class="kpi-val">${stats.filtered_out}</div><div class="kpi-sub">Failed paywall / depth / concepts</div></div>
  `;

  const platEl = document.getElementById("platform-breakdown");
  const entries = Object.entries(stats.by_platform || {});
  const maxV = Math.max(1, ...entries.map((e) => e[1]));
  platEl.innerHTML = entries.length
    ? `<h4 class="section-sub">Eligible Resources by Platform</h4>` +
      entries
        .map(
          ([p, c]) => `<div class="pbar-row"><span class="pbar-name">${esc(p)}</span><div class="progress-track grow"><div class="progress-fill" style="width:${(c / maxV) * 100}%"></div></div><span>${c}</span></div>`
        )
        .join("")
    : `<p class="muted mt-16">No eligible resources yet. Add a skill and click "Add &amp; Seek".</p>`;

  document.getElementById("jobs-count-badge").textContent = `${jobs.length} jobs`;
  const jobsEl = document.getElementById("jobs-list");
  jobsEl.innerHTML = jobs.length
    ? jobs
        .map(
          (j) => `
      <div class="job-item">
        <div class="job-top">
          <span>${esc(j.skill_name)} · <span class="muted">${esc(j.stage)}</span></span>
          <span class="badge ${j.status === "completed" ? "ok" : j.status === "failed" ? "fail" : "primary"}">${esc(j.status)} (${j.progress}%)</span>
        </div>
        <div class="progress-track"><div class="progress-fill" style="width:${j.progress}%"></div></div>
        <div class="job-logs">${(j.logs || []).slice(-4).map(esc).join("<br/>")}</div>
      </div>`
        )
        .join("")
    : `<p class="muted">No crawl jobs yet.</p>`;
}

// Skills
function renderSkills(skills) {
  const wrap = document.getElementById("skills-table-wrap");
  if (!skills.length) {
    wrap.innerHTML = `<p class="muted">No skills in taxonomy yet. Add one above or load sample K1 skills.</p>`;
    return;
  }
  wrap.innerHTML = `
    <table>
      <thead><tr><th>Skill</th><th>Category</th><th>Core Concepts</th><th>Resources</th><th>Top Pick</th><th>Status</th><th>Actions</th></tr></thead>
      <tbody>
        ${skills
          .map(
            (s) => `
          <tr>
            <td><strong>${esc(s.canonical_name)}</strong><br/><span class="muted">${esc((s.aliases || []).join(", "))}</span></td>
            <td>${esc(s.category)}</td>
            <td><div class="chips-wrap">${(s.core_concepts || []).slice(0, 5).map((c) => `<span class="badge neutral">${esc(c)}</span>`).join("")}${s.core_concepts?.length > 5 ? `<span class="muted">+${s.core_concepts.length - 5} more</span>` : ""}</div></td>
            <td><strong>${s.resource_count}</strong> eligible (${s.approved_count} approved)</td>
            <td>${s.top_pick_title ? esc(s.top_pick_title) : `<span class="muted">—</span>`}</td>
            <td><span class="badge ${s.status === "completed" ? "ok" : s.status === "failed" ? "fail" : "neutral"}">${esc(s.status)}</span></td>
            <td>
              <div class="chips-wrap">
                <button class="m3-btn tonal" onclick="crawlSkill('${esc(s.skill_id)}')">Seek</button>
                <button class="m3-btn danger" onclick="removeSkill('${esc(s.skill_id)}')">Delete</button>
              </div>
            </td>
          </tr>`
          )
          .join("")}
      </tbody>
    </table>`;
}

function populateSkillFilter(skills) {
  const sel = document.getElementById("res-skill-filter");
  const cur = sel.value;
  sel.innerHTML = `<option value="">All Skills (${skills.length})</option>` + skills.map((s) => `<option value="${esc(s.skill_id)}">${esc(s.canonical_name)}</option>`).join("");
  sel.value = cur;
}

window.crawlSkill = async (skillId) => {
  try {
    await api("/api/crawl", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ skill_ids: [skillId] }) });
    toast(`Started Resource Seeker for ${skillId}`);
    switchView("dashboard");
    refreshAll();
  } catch (err) {
    toast(err.message);
  }
};

window.removeSkill = async (skillId) => {
  await api(`/api/skills/${skillId}`, { method: "DELETE" });
  toast(`Deleted ${skillId}`);
  refreshAll();
};

// Resources
async function loadResources() {
  const sid = document.getElementById("res-skill-filter").value;
  const st = document.getElementById("res-status-filter").value;
  const elig = document.getElementById("res-eligible-only").checked;
  const params = new URLSearchParams();
  if (sid) params.set("skill_id", sid);
  if (st) params.set("status", st);
  if (elig) params.set("eligible_only", "true");
  const list = await api(`/api/resources?${params.toString()}`);
  state.resources = list;
  renderResources(list);
}

function renderResources(list) {
  const el = document.getElementById("resources-list");
  if (!list.length) {
    el.innerHTML = `<div class="m3-card"><p class="muted">No resources match the current filters.</p></div>`;
    return;
  }
  el.innerHTML = list
    .map((r) => {
      const cov = r.concept_coverage || {};
      const brk = r.ranking_breakdown || {};
      const checks = (r.eligibility_report?.checks || [])
        .map((c) => `<span class="badge ${c.passed ? "ok" : "fail"}" title="${esc(c.detail)}">${c.passed ? "✓" : "✕"} ${esc(c.name)}</span>`)
        .join("");
      const coveredChips = (cov.covered_concepts || []).map((c) => `<span class="badge ok">${esc(c)}</span>`).join("");
      const missingChips = (cov.missing_concepts || []).map((c) => `<span class="badge fail">${esc(c)}</span>`).join("");

      return `
      <div class="res-card ${r.is_top_pick ? "top-pick" : ""}">
        <div class="res-head">
          <div>
            <div class="chips-wrap" style="margin-bottom:6px">
              ${r.is_top_pick ? `<span class="badge primary">★ #1 TOP PICK</span>` : r.rank ? `<span class="badge neutral">#${r.rank}</span>` : ""}
              <span class="badge neutral">${esc(r.skill_id)}</span>
              <span class="badge neutral">${esc(r.platform)} · ${esc(r.type)}</span>
              <span class="badge neutral">${esc(r.level)} · ${r.est_hours}h · ${esc(r.cost)}</span>
              <span class="badge ${r.status === "approved" ? "ok" : r.status === "rejected" ? "fail" : "primary"}">${esc(r.status)}</span>
            </div>
            <a class="res-title" href="${esc(r.url)}" target="_blank" rel="noopener">${esc(r.title)}</a>
            <div class="muted">${esc(r.provider)}</div>
          </div>
          <div class="score-pill">${r.score.toFixed(1)}</div>
        </div>

        <p class="muted">${esc(r.notes || cov.depth_notes || "")}</p>

        <div>
          <div class="muted" style="margin-bottom:4px">Eligibility Gates</div>
          <div class="chips-wrap">${checks}</div>
        </div>

        <div>
          <div class="muted" style="margin-bottom:4px">Concept Coverage: <strong>${Math.round((cov.coverage_ratio || 0) * 100)}%</strong> (${(cov.covered_concepts || []).length}/${cov.total_concepts || 0})</div>
          <div class="chips-wrap">${coveredChips}${missingChips}</div>
        </div>

        <div class="metrics-row">
          <div class="metric-box"><span>Authority</span><b>${brk.authority_score ?? 0}</b></div>
          <div class="metric-box"><span>Concepts</span><b>${brk.concept_depth_score ?? 0}</b></div>
          <div class="metric-box"><span>Pedagogy</span><b>${brk.pedagogy_score ?? 0}</b></div>
          <div class="metric-box"><span>Engage</span><b>${brk.engagement_score ?? 0}</b></div>
          <div class="metric-box"><span>Fresh</span><b>${brk.freshness_score ?? 0}</b></div>
        </div>

        <div class="form-actions">
          <a class="m3-btn text" href="${esc(r.url)}" target="_blank" rel="noopener">Open Link</a>
          <button class="m3-btn tonal" onclick="setResStatus('${esc(r.resource_id)}', 'approved', true)">Approve (K2)</button>
          <button class="m3-btn danger" onclick="setResStatus('${esc(r.resource_id)}', 'rejected', true)">Reject</button>
        </div>
      </div>`;
    })
    .join("");
}

window.setResStatus = async (rid, status, hv) => {
  await api(`/api/resources/${rid}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status, human_verified: hv }),
  });
  toast(`Resource marked as ${status}`);
  refreshAll();
};

document.getElementById("res-skill-filter").addEventListener("change", loadResources);
document.getElementById("res-status-filter").addEventListener("change", loadResources);
document.getElementById("res-eligible-only").addEventListener("change", loadResources);

// LLMs
function renderLLMs(llms) {
  const active = llms.find((l) => l.is_active && l.is_default) || llms.find((l) => l.is_active);
  document.getElementById("active-llm-label").textContent = active ? `${active.name} (${active.model})` : "No LLM Connected";

  const el = document.getElementById("llm-list");
  if (!llms.length) {
    el.innerHTML = `<p class="muted">No LLM providers configured yet. Add OpenAI, Gemini, Claude, Ollama, or any OpenAI-compatible API on the left.</p>`;
    return;
  }
  el.innerHTML = llms
    .map(
      (l) => `
    <div class="job-item">
      <div class="job-top">
        <span>${esc(l.name)} <span class="badge neutral">${esc(l.provider_type)}</span> ${l.is_default ? `<span class="badge primary">Default</span>` : ""}</span>
        <span class="badge ${l.is_active ? "ok" : "neutral"}">${l.is_active ? "Active" : "Disabled"}</span>
      </div>
      <div class="muted" style="margin:6px 0">Model: <code>${esc(l.model)}</code> · Key: <code>${esc(l.api_key_masked || "none")}</code> ${l.base_url ? `· ${esc(l.base_url)}` : ""}</div>
      ${l.last_test_status ? `<div class="muted">Last test: ${esc(l.last_test_status)}</div>` : ""}
      <div class="form-actions">
        <button class="m3-btn tonal" onclick="testLLM(${l.id})">Test Connection</button>
        <button class="m3-btn danger" onclick="deleteLLM(${l.id})">Delete</button>
      </div>
    </div>`
    )
    .join("");
}

window.testLLM = async (id) => {
  toast("Testing LLM connection...");
  const res = await api(`/api/llm-providers/${id}/test`, { method: "POST" });
  toast(res.ok ? `Connected: ${res.reply}` : `Failed: ${res.error}`);
  refreshAll();
};

window.deleteLLM = async (id) => {
  await api(`/api/llm-providers/${id}`, { method: "DELETE" });
  toast("Provider deleted");
  refreshAll();
};

document.getElementById("ollama-discover-btn").addEventListener("click", async () => {
  const baseUrl = document.getElementById("llm-baseurl").value || "http://localhost:11434";
  const box = document.getElementById("ollama-models-box");
  box.innerHTML = `<span class="muted">Checking Ollama...</span>`;
  const res = await api(`/api/llm-providers/ollama/models?base_url=${encodeURIComponent(baseUrl)}`);
  if (!res.ok || !res.models.length) {
    box.innerHTML = `<span class="muted">No local Ollama models found (${esc(res.error || "make sure Ollama is running")}).</span>`;
    return;
  }
  box.innerHTML = res.models
    .map((m) => `<button type="button" class="chip-btn" onclick="pickOllamaModel('${esc(m)}')">${esc(m)}</button>`)
    .join("");
});

window.pickOllamaModel = (m) => {
  document.getElementById("llm-type").value = "ollama";
  document.getElementById("llm-model").value = m;
  if (!document.getElementById("llm-name").value) document.getElementById("llm-name").value = `Ollama ${m}`;
  if (!document.getElementById("llm-baseurl").value) document.getElementById("llm-baseurl").value = "http://localhost:11434";
};

document.getElementById("llm-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const body = {
    name: document.getElementById("llm-name").value,
    provider_type: document.getElementById("llm-type").value,
    model: document.getElementById("llm-model").value,
    base_url: document.getElementById("llm-baseurl").value,
    api_key: document.getElementById("llm-apikey").value,
    temperature: parseFloat(document.getElementById("llm-temp").value || "0.2"),
    is_active: true,
    is_default: document.getElementById("llm-default").checked,
  };
  await api("/api/llm-providers", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  e.target.reset();
  toast("LLM Provider saved!");
  refreshAll();
});

// Settings
function renderSettings(s) {
  if (!s) return;
  document.getElementById("set-min-cov").value = s.eligibility.min_concept_coverage;
  document.getElementById("set-min-words").value = s.eligibility.min_article_words;
  document.getElementById("set-min-video").value = s.eligibility.min_video_minutes;
  document.getElementById("set-max-age").value = s.eligibility.max_age_years;
  document.getElementById("set-lang").value = s.eligibility.target_language;
  document.getElementById("set-min-res").value = s.eligibility.min_resources_per_skill;
  document.getElementById("set-max-res").value = s.eligibility.max_resources_per_skill;
  document.getElementById("set-allow-login").checked = s.eligibility.allow_login_required;

  document.getElementById("w-concept").value = s.ranking_weights.concept_depth;
  document.getElementById("w-auth").value = s.ranking_weights.authority;
  document.getElementById("w-ped").value = s.ranking_weights.pedagogy;
  document.getElementById("w-eng").value = s.ranking_weights.engagement;
  document.getElementById("w-fresh").value = s.ranking_weights.freshness;

  document.getElementById("plat-youtube").checked = s.platforms.youtube;
  document.getElementById("plat-github").checked = s.platforms.github;
  document.getElementById("plat-devto").checked = s.platforms.devto;
  document.getElementById("plat-hn").checked = s.platforms.hackernews;
  document.getElementById("plat-reddit").checked = s.platforms.reddit;
  document.getElementById("plat-docs").checked = s.platforms.official_docs;
  document.getElementById("plat-mooc").checked = s.platforms.coursera_edx_fcc;
  document.getElementById("plat-web").checked = s.platforms.web_search;

  document.getElementById("key-yt").value = s.search_keys.youtube_api_key || "";
  document.getElementById("key-gh").value = s.search_keys.github_token || "";
  document.getElementById("key-tavily").value = s.search_keys.tavily_api_key || "";
  document.getElementById("key-serper").value = s.search_keys.serper_api_key || "";
  document.getElementById("key-brave").value = s.search_keys.brave_api_key || "";
}

document.getElementById("settings-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const payload = {
    eligibility: {
      min_concept_coverage: parseFloat(document.getElementById("set-min-cov").value),
      min_article_words: parseInt(document.getElementById("set-min-words").value, 10),
      min_video_minutes: parseInt(document.getElementById("set-min-video").value, 10),
      max_age_years: parseInt(document.getElementById("set-max-age").value, 10),
      target_language: document.getElementById("set-lang").value,
      min_resources_per_skill: parseInt(document.getElementById("set-min-res").value, 10),
      max_resources_per_skill: parseInt(document.getElementById("set-max-res").value, 10),
      allow_login_required: document.getElementById("set-allow-login").checked,
    },
    ranking_weights: {
      concept_depth: parseFloat(document.getElementById("w-concept").value),
      authority: parseFloat(document.getElementById("w-auth").value),
      pedagogy: parseFloat(document.getElementById("w-ped").value),
      engagement: parseFloat(document.getElementById("w-eng").value),
      freshness: parseFloat(document.getElementById("w-fresh").value),
    },
    platforms: {
      youtube: document.getElementById("plat-youtube").checked,
      github: document.getElementById("plat-github").checked,
      devto: document.getElementById("plat-devto").checked,
      hackernews: document.getElementById("plat-hn").checked,
      reddit: document.getElementById("plat-reddit").checked,
      official_docs: document.getElementById("plat-docs").checked,
      coursera_edx_fcc: document.getElementById("plat-mooc").checked,
      web_search: document.getElementById("plat-web").checked,
    },
    search_keys: {
      youtube_api_key: document.getElementById("key-yt").value,
      github_token: document.getElementById("key-gh").value,
      tavily_api_key: document.getElementById("key-tavily").value,
      serper_api_key: document.getElementById("key-serper").value,
      brave_api_key: document.getElementById("key-brave").value,
    },
  };
  await api("/api/settings", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
  toast("Configuration saved!");
  refreshAll();
});

// Quick Actions & Forms
document.getElementById("quick-crawl-btn").addEventListener("click", async () => {
  const name = document.getElementById("quick-skill-input").value.trim();
  if (!name) return;
  try {
    const sk = await api("/api/skills", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ canonical_name: name }) });
    document.getElementById("quick-skill-input").value = "";
    await api("/api/crawl", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ skill_ids: [sk.skill_id] }) });
    toast(`Seeking resources for ${sk.canonical_name}...`);
    refreshAll();
  } catch (err) {
    toast(err.message);
  }
});

document.getElementById("seed-sample-btn").addEventListener("click", async () => {
  await api("/api/skills/seed-sample", { method: "POST" });
  toast("Loaded sample K1 skills (Docker, SQL, React)");
  refreshAll();
});

document.getElementById("single-skill-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const aliases = document.getElementById("sk-aliases").value.split(",").map((x) => x.trim()).filter(Boolean);
  await api("/api/skills", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      canonical_name: document.getElementById("sk-name").value,
      category: document.getElementById("sk-category").value || "general",
      aliases,
      type: document.getElementById("sk-type").value,
      description: document.getElementById("sk-desc").value,
    }),
  });
  e.target.reset();
  toast("Skill saved!");
  refreshAll();
});

document.getElementById("bulk-add-btn").addEventListener("click", async () => {
  const txt = document.getElementById("bulk-skills-text").value;
  if (!txt.trim()) return;
  const res = await api("/api/skills/bulk", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ skills_text: txt }) });
  document.getElementById("bulk-skills-text").value = "";
  toast(`Added ${res.count} skills`);
  refreshAll();
});

document.getElementById("k1-file-input").addEventListener("change", async (e) => {
  const file = e.target.files[0];
  if (!file) return;
  const fd = new FormData();
  fd.append("file", file);
  const res = await api("/api/skills/import-k1", { method: "POST", body: fd });
  toast(`Imported ${res.count} skills from K1`);
  refreshAll();
});

document.getElementById("crawl-pending-btn").addEventListener("click", async () => {
  const pending = state.skills.filter((s) => s.status === "pending" || s.resource_count === 0).map((s) => s.skill_id);
  if (!pending.length) return toast("No pending skills to crawl.");
  try {
    await api("/api/crawl", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ skill_ids: pending }) });
    toast(`Launched crawl for ${pending.length} skills`);
    switchView("dashboard");
    refreshAll();
  } catch (err) {
    toast(err.message);
  }
});

// Wiki
async function loadWikiList() {
  const res = await api("/api/wiki");
  state.wikiPages = res.pages || [];
  const nav = document.getElementById("wiki-nav");
  nav.innerHTML = state.wikiPages
    .map((p) => `<button class="wiki-link ${p === state.currentWiki ? "active" : ""}" onclick="loadWikiPage('${esc(p)}')">${esc(p.replace(/_/g, " "))}</button>`)
    .join("");
  if (state.wikiPages.includes("Home")) await loadWikiPage("Home");
  else if (state.wikiPages.length) await loadWikiPage(state.wikiPages[0]);
}

window.loadWikiPage = async (page) => {
  state.currentWiki = page;
  document.querySelectorAll(".wiki-link").forEach((b) => b.classList.toggle("active", b.textContent.replace(/ /g, "_") === page));
  const data = await api(`/api/wiki/${encodeURIComponent(page)}`);
  document.getElementById("wiki-content").innerHTML = data.html;
};

document.getElementById("refresh-btn").addEventListener("click", refreshAll);

// Poll jobs every 4 seconds when any job is running
setInterval(() => {
  if (state.jobs.some((j) => j.status === "running")) {
    refreshAll();
  }
}, 4000);

const initialHash = window.location.hash.replace("#", "").trim();
if (initialHash && VIEW_META[initialHash]) {
  switchView(initialHash);
}

refreshAll();
