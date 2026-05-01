const state = {
  incidents: [],
  selectedCase: null,
  report: null,
  activeTab: "logs",
  timelineFilter: "all",
};

const els = {
  caseList: document.getElementById("caseList"),
  incidentTitle: document.getElementById("incidentTitle"),
  statusGrid: document.getElementById("statusGrid"),
  summaryText: document.getElementById("summaryText"),
  confidenceValue: document.getElementById("confidenceValue"),
  hypotheses: document.getElementById("hypotheses"),
  agentRun: document.getElementById("agentRun"),
  actions: document.getElementById("actions"),
  timeline: document.getElementById("timeline"),
  timelineFilter: document.getElementById("timelineFilter"),
  evidenceBody: document.getElementById("evidenceBody"),
  refreshBtn: document.getElementById("refreshBtn"),
  saveBtn: document.getElementById("saveBtn"),
  exportMd: document.getElementById("exportMd"),
  exportJson: document.getElementById("exportJson"),
  toast: document.getElementById("toast"),
};

init();

async function init() {
  bindEvents();
  await loadIncidents();
}

function bindEvents() {
  els.refreshBtn.addEventListener("click", () => {
    if (state.selectedCase) analyze(state.selectedCase);
  });
  els.saveBtn.addEventListener("click", saveReport);
  els.timelineFilter.addEventListener("change", (event) => {
    state.timelineFilter = event.target.value;
    renderTimeline();
  });
  document.querySelectorAll(".tab").forEach((button) => {
    button.addEventListener("click", () => {
      document.querySelectorAll(".tab").forEach((tab) => tab.classList.remove("active"));
      button.classList.add("active");
      state.activeTab = button.dataset.tab;
      renderEvidence();
    });
  });
}

async function loadIncidents() {
  try {
    const data = await getJson("/api/incidents");
    state.incidents = data.incidents || [];
    renderCases();
    if (state.incidents.length) {
      analyze(state.incidents[0].slug);
    }
  } catch (error) {
    toast(`Failed to load incidents: ${error.message}`);
  }
}

async function analyze(caseSlug) {
  state.selectedCase = caseSlug;
  setLoading();
  renderCases();
  try {
    const report = await getJson(`/api/analyze?case=${encodeURIComponent(caseSlug)}`);
    state.report = report;
    renderAll();
  } catch (error) {
    toast(`Analysis failed: ${error.message}`);
  }
}

function renderCases() {
  els.caseList.innerHTML = "";
  if (!state.incidents.length) {
    els.caseList.innerHTML = `<div class="empty">未找到事故案例。</div>`;
    return;
  }
  state.incidents.forEach((item) => {
    const button = document.createElement("button");
    button.className = `case-btn ${item.slug === state.selectedCase ? "active" : ""}`;
    button.type = "button";
    button.innerHTML = `
      <div class="case-row">
        <div class="case-title">${escapeHtml(item.title)}</div>
        <span class="badge ${escapeHtml(item.severity.toLowerCase())}">${escapeHtml(item.severity)}</span>
      </div>
      <div class="case-meta">${escapeHtml(item.service)} · ${escapeHtml(item.started_at || "unknown")}</div>
    `;
    button.addEventListener("click", () => analyze(item.slug));
    els.caseList.appendChild(button);
  });
}

function setLoading() {
  els.incidentTitle.textContent = "正在分析事故...";
  els.summaryText.textContent = "Agent 正在收集证据、排序根因假设并生成处置计划。";
  els.confidenceValue.textContent = "0%";
  els.statusGrid.innerHTML = "";
  els.hypotheses.innerHTML = `<div class="empty">正在进行根因分析...</div>`;
  els.agentRun.innerHTML = `<div class="empty">等待分析流水线输出...</div>`;
  els.actions.innerHTML = `<div class="empty">正在生成处置计划...</div>`;
  els.timeline.innerHTML = `<div class="empty">正在构建时间线...</div>`;
  els.evidenceBody.innerHTML = `<div class="empty">正在收集证据...</div>`;
}

function renderAll() {
  const report = state.report;
  const incident = report.incident || {};
  els.incidentTitle.textContent = incident.title || report.case_id;
  els.summaryText.textContent = report.summary || "No summary available.";
  const confidence = report.hypotheses?.[0]?.confidence || 0;
  els.confidenceValue.textContent = `${Math.round(confidence * 100)}%`;
  els.exportMd.href = `/api/export?case=${encodeURIComponent(state.selectedCase)}&format=markdown`;
  els.exportJson.href = `/api/export?case=${encodeURIComponent(state.selectedCase)}&format=json`;
  renderStatus();
  renderHypotheses();
  renderAgents();
  renderActions();
  renderTimeline();
  renderEvidence();
}

function renderStatus() {
  const incident = state.report.incident || {};
  const inventory = state.report.artifacts?.evidence_inventory || {};
  const stats = [
    ["事故等级", incident.severity || state.report.severity || "unknown"],
    ["影响服务", incident.service || "unknown"],
    ["日志行数", inventory.log_lines ?? 0],
    ["Trace Span", inventory.trace_spans ?? 0],
  ];
  els.statusGrid.innerHTML = stats
    .map(([label, value]) => `<div class="stat"><span>${escapeHtml(label)}</span><strong>${escapeHtml(String(value))}</strong></div>`)
    .join("");
}

function renderHypotheses() {
  const hypotheses = state.report.hypotheses || [];
  if (!hypotheses.length) {
    els.hypotheses.innerHTML = `<div class="empty">暂未生成根因假设。</div>`;
    return;
  }
  els.hypotheses.innerHTML = hypotheses
    .map((item, index) => {
      const evidence = (item.evidence || []).map((line) => `<li>${escapeHtml(line)}</li>`).join("");
      const checks = (item.suggested_validation || []).map((line) => `<li>${escapeHtml(line)}</li>`).join("");
      return `
        <article class="hypothesis">
          <div class="hypothesis-head">
            <div class="hypothesis-title">${index + 1}. ${escapeHtml(item.title)}</div>
            <span class="confidence-pill">${Math.round(item.confidence * 100)}%</span>
          </div>
          <p>${escapeHtml(item.why || "")}</p>
          <ul class="evidence-list">${evidence}</ul>
          <details>
            <summary>验证步骤</summary>
            <ul class="evidence-list">${checks}</ul>
          </details>
        </article>
      `;
    })
    .join("");
}

function renderAgents() {
  const agents = state.report.agent_results || [];
  els.agentRun.innerHTML = agents
    .map(
      (item) => `
      <div class="agent-step">
        <div>
          <div class="agent-name">${escapeHtml(item.agent)}</div>
          <div class="agent-summary">${escapeHtml(item.summary)}</div>
        </div>
        <span class="confidence-pill">${Math.round((item.confidence || 0) * 100)}%</span>
      </div>
    `
    )
    .join("");
}

function renderActions() {
  const actions = state.report.actions || [];
  if (!actions.length) {
    els.actions.innerHTML = `<div class="empty">暂未生成处置动作。</div>`;
    return;
  }
  els.actions.innerHTML = actions
    .map(
      (item) => `
        <article class="action">
          <div class="action-head">
            <div class="action-title">${escapeHtml(item.action_id)} · ${escapeHtml(item.title)}</div>
            <span class="badge ${escapeHtml(item.priority.toLowerCase())}">${escapeHtml(item.priority)}</span>
          </div>
          <p>${escapeHtml(item.command_or_check)}</p>
          <ul class="evidence-list">
            <li>负责人: ${escapeHtml(item.owner)}</li>
            <li>阶段: ${escapeHtml(item.phase)}</li>
            <li>预期效果: ${escapeHtml(item.expected_effect)}</li>
            <li>回滚方式: ${escapeHtml(item.rollback)}</li>
          </ul>
        </article>
      `
    )
    .join("");
}

function renderTimeline() {
  const timeline = state.report?.timeline || [];
  const filtered = state.timelineFilter === "all" ? timeline : timeline.filter((item) => item.severity === state.timelineFilter);
  if (!filtered.length) {
    els.timeline.innerHTML = `<div class="empty">没有符合筛选条件的时间线事件。</div>`;
    return;
  }
  els.timeline.innerHTML = filtered
    .map(
      (item) => `
      <div class="timeline-event">
        <div class="timeline-time">${escapeHtml(shortTime(item.timestamp))}</div>
        <div class="timeline-card ${escapeHtml(item.severity || "info")}">
          <div class="timeline-kind">${escapeHtml(item.source)} · ${escapeHtml(item.kind)}</div>
          <div class="timeline-summary">${escapeHtml(item.summary)}</div>
          ${item.evidence_ref ? `<div class="agent-summary">${escapeHtml(item.evidence_ref)}</div>` : ""}
        </div>
      </div>
    `
    )
    .join("");
}

function renderEvidence() {
  const artifacts = state.report?.artifacts || {};
  if (state.activeTab === "logs") {
    const patterns = artifacts.log_triage?.top_patterns || [];
    els.evidenceBody.innerHTML = renderEvidenceGrid(
      patterns.map((item) => ({
        title: `${item.service} · ${item.level} · ${item.count}x`,
        body: item.example,
        meta: item.evidence_ref,
      }))
    );
  } else if (state.activeTab === "metrics") {
    const anomalies = artifacts.metric_anomalies?.anomalies || [];
    els.evidenceBody.innerHTML = renderEvidenceGrid(
      anomalies.map((item) => ({
        title: `${item.service}.${item.metric}`,
        body: `Peak ${item.peak}; baseline ${item.baseline}; multiplier ${item.multiplier}x`,
        meta: item.evidence_ref,
      }))
    );
  } else if (state.activeTab === "traces") {
    const spans = artifacts.trace_analysis?.slow_examples || [];
    els.evidenceBody.innerHTML = renderEvidenceGrid(
      spans.map((item) => ({
        title: `${item.service} ${item.operation}`,
        body: `${item.dependency || "internal"} · ${item.duration_ms}ms · ${item.status}`,
        meta: item.evidence_ref,
      }))
    );
  } else if (state.activeTab === "changes") {
    const changes = artifacts.change_correlation?.correlated_changes || [];
    els.evidenceBody.innerHTML = renderEvidenceGrid(
      changes.map((item) => ({
        title: `${item.service} ${item.version}`,
        body: `${item.delta_from_start} from start · risk ${Math.round(item.risk_score * 100)}% · ${item.changes.join("; ")}`,
        meta: item.author,
      }))
    );
  } else if (state.activeTab === "risk") {
    const risk = artifacts.risk_assessment?.risk_matrix || [];
    els.evidenceBody.innerHTML = renderEvidenceGrid(
      risk.map((item) => ({
        title: item.action,
        body: `Benefit: ${item.benefit}; Risk: ${item.risk}; Blast radius: ${item.blast_radius}`,
        meta: item.preconditions.join(" · "),
      }))
    );
  }
}

function renderEvidenceGrid(items) {
  if (!items.length) return `<div class="empty">该分类下暂无证据。</div>`;
  return `
    <div class="evidence-grid">
      ${items
        .map(
          (item) => `
          <article class="evidence-item">
            <div class="hypothesis-title">${escapeHtml(item.title)}</div>
            <p>${escapeHtml(item.body || "")}</p>
            <p class="mono">${escapeHtml(item.meta || "")}</p>
          </article>
        `
        )
        .join("")}
    </div>
  `;
}

async function saveReport() {
  if (!state.selectedCase) return;
  try {
    const response = await fetch("/api/save-report", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ case: state.selectedCase }),
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const payload = await response.json();
    toast(`报告已保存到 ${payload.out_dir}`);
  } catch (error) {
    toast(`保存失败: ${error.message}`);
  }
}

async function getJson(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}

function toast(message) {
  els.toast.textContent = message;
  els.toast.classList.add("show");
  window.setTimeout(() => els.toast.classList.remove("show"), 3200);
}

function shortTime(timestamp) {
  if (!timestamp) return "unknown";
  return timestamp.replace("T", " ").replace("Z", " UTC");
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

