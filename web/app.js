const view = document.getElementById("view");
const title = document.getElementById("title");
const subtitle = document.getElementById("subtitle");
const metricsEl = document.getElementById("metrics");
const banner = document.getElementById("banner");

const copy = {
  exceptions: ["Exceptions", "Claims where PolicyAdmin, ClaimsCore, and BankLedger do not agree"],
  books: ["Three books", "One row per claim. A clean match needs an active policy and a payment that equals the claim"],
  ingest: ["Ingest", "Retries, duplicate webhooks, and the last recon run"],
  evals: ["Evals", "Release gates for recon coverage, agent recommendations, and webhook idempotency"],
  audit: ["Audit", "Who investigated or decided an exception"],
};

const state = { kind: "all", query: "" };

function esc(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function money(cents) {
  if (cents == null || Number.isNaN(Number(cents))) return "—";
  return (Number(cents) / 100).toLocaleString("en-US", { style: "currency", currency: "USD" });
}

function showBanner(message) {
  banner.hidden = !message;
  banner.textContent = message || "";
}

async function api(path, options) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail || detail;
    } catch (_err) {
      detail = "request failed";
    }
    throw new Error(detail || "request failed");
  }
  return res.json();
}

function metric(label, value) {
  return `<div class="metric"><b>${esc(value)}</b><span>${esc(label)}</span></div>`;
}

async function loadMetrics() {
  const m = await api("/api/metrics");
  metricsEl.innerHTML = [
    metric("Claims", m.claims),
    metric("Payments", m.payments),
    metric("Open", m.open_exceptions),
    metric("Accepted", m.accepted),
  ].join("");
}

function pretty(value) {
  return String(value || "").replaceAll("_", " ");
}

async function renderExceptions() {
  const rows = await api("/api/exceptions");
  const kinds = ["all", ...new Set(rows.map((r) => r.kind))];
  const filtered = rows.filter((r) => {
    if (state.kind !== "all" && r.kind !== state.kind) return false;
    if (!state.query) return true;
    return [r.id, r.claim_id, r.kind, r.detail, r.recommendation].join(" ").toLowerCase().includes(state.query);
  });
  view.innerHTML = `
    <div class="toolbar">
      ${kinds.map((kind) => `<button class="chip ${state.kind === kind ? "active" : ""}" data-kind="${esc(kind)}" type="button">${esc(pretty(kind))}</button>`).join("")}
      <button class="secondary" id="recon" type="button">Run recon</button>
      <input id="search" type="search" placeholder="Claim, kind, detail" value="${esc(state.query)}" />
    </div>
    <div class="table-wrap">
      <table>
        <thead><tr><th>Exception</th><th>Claim</th><th>Kind</th><th>Severity</th><th>Detail</th><th>Recommendation</th></tr></thead>
        <tbody>
          ${filtered.map((r) => `
            <tr data-id="${esc(r.id)}" tabindex="0">
              <td class="mono">${esc(r.id)}</td>
              <td class="mono">${esc(r.claim_id)}</td>
              <td>${esc(pretty(r.kind))}</td>
              <td class="${esc(r.severity)}">${esc(r.severity)}</td>
              <td>${esc(r.detail)}</td>
              <td>${esc(r.recommendation || "not run")}</td>
            </tr>`).join("") || `<tr><td colspan="6" class="empty">No exceptions match this filter</td></tr>`}
        </tbody>
      </table>
    </div>`;
  view.querySelectorAll("[data-kind]").forEach((btn) => {
    btn.onclick = () => {
      state.kind = btn.dataset.kind;
      renderExceptions();
    };
  });
  document.getElementById("recon").onclick = async () => {
    await api("/api/recon/run", { method: "POST" });
    renderExceptions();
    loadMetrics();
  };
  const search = document.getElementById("search");
  search.oninput = () => {
    state.query = search.value.trim().toLowerCase();
    renderExceptions();
    const again = document.getElementById("search");
    again.focus();
    again.setSelectionRange(again.value.length, again.value.length);
  };
  view.querySelectorAll("tr[data-id]").forEach((row) => {
    const open = () => renderException(row.dataset.id);
    row.addEventListener("click", open);
    row.addEventListener("keydown", (event) => {
      if (event.key === "Enter") open();
    });
  });
}

function bookCard(label, value, note) {
  return `<article><span>${esc(label)}</span><b>${esc(value)}</b><span>${esc(note)}</span></article>`;
}

async function renderException(id) {
  const item = await api(`/api/exceptions/${id}`);
  title.textContent = item.claim_id;
  subtitle.textContent = pretty(item.kind);
  const claim = item.claim || {};
  const policy = item.policy || {};
  const paid = (item.payments || []).reduce((sum, p) => sum + (p.amount_cents || 0), 0);
  const tools = (item.evidence || []).map((step) => {
    const result = step.result;
    let summary = "no row";
    if (Array.isArray(result)) summary = `${result.length} payment${result.length === 1 ? "" : "s"}`;
    else if (result && result.claim_id) summary = `${result.claim_id} · ${money(result.amount_cents)}`;
    else if (result && result.policy_id) summary = `${result.policy_id} · ${result.status} · ${result.member_name}`;
    return `<li><strong>${esc(step.tool)}</strong><span class="muted">${esc(summary)}</span></li>`;
  }).join("") || "<li class='muted'>Investigator has not run</li>";
  view.innerHTML = `
    <div class="row-actions case-actions">
      <button class="secondary" id="back" type="button">Back to exceptions</button>
      <button class="primary" id="investigate" type="button">Investigate</button>
    </div>
    <div class="books">
      ${bookCard("PolicyAdmin", policy.status || "missing", policy.member_name || item.claim_id)}
      ${bookCard("ClaimsCore", money(claim.amount_cents), claim.service_date || "no claim row")}
      ${bookCard("BankLedger", money(paid), `${(item.payments || []).length} payment${(item.payments || []).length === 1 ? "" : "s"}`)}
    </div>
    <div class="grid">
      <div class="panel">
        <div class="mono">${esc(item.id)} · ${esc(item.severity)}</div>
        <p>${esc(item.detail)}</p>
        <p>Recommendation: <strong>${esc(item.recommendation || "not run")}</strong></p>
        <p class="muted">${esc(item.rationale || "Run investigate to write a rationale the night desk can replay.")}</p>
        <strong>Tool trail</strong>
        <ul class="tools">${tools}</ul>
      </div>
      <div class="panel">
        <strong>Human decision</strong>
        <p class="muted">The investigator cannot pay or reverse a claim. Accepting a recommendation still does not move money.</p>
        <label for="actor">Actor</label>
        <input id="actor" value="L. Cho" />
        <label for="notes">Notes</label>
        <textarea id="notes" rows="4"></textarea>
        <div class="row-actions">
          <button class="primary" data-decision="accept" type="button">Accept recommendation</button>
          <button class="secondary" data-decision="reject" type="button">Reject</button>
          <button class="secondary" data-decision="escalate" type="button">Escalate</button>
        </div>
        <p id="msg" class="fail"></p>
      </div>
    </div>`;
  document.getElementById("back").onclick = () => show("exceptions");
  document.getElementById("investigate").onclick = async () => {
    await api(`/api/exceptions/${id}/investigate`, { method: "POST" });
    renderException(id);
  };
  view.querySelectorAll("[data-decision]").forEach((btn) => {
    btn.onclick = async () => {
      try {
        await api(`/api/exceptions/${id}/decide`, {
          method: "POST",
          body: JSON.stringify({
            actor: document.getElementById("actor").value,
            decision: btn.dataset.decision,
            notes: document.getElementById("notes").value,
          }),
        });
        show("exceptions");
      } catch (err) {
        document.getElementById("msg").textContent = err.message || "Investigate the exception before deciding";
      }
    };
  });
}

async function renderBooks() {
  const rows = await api("/api/books");
  const breaks = rows.filter((r) => !r.agrees).length;
  view.innerHTML = `
    <p class="muted">${esc(breaks)} of ${esc(rows.length)} claims do not agree across the three books.</p>
    <div class="table-wrap">
      <table>
        <thead><tr><th>Claim</th><th>Member</th><th>Policy</th><th>ClaimsCore</th><th>BankLedger</th><th>Match</th></tr></thead>
        <tbody>
          ${rows.map((r) => `
            <tr>
              <td class="mono">${esc(r.claim_id)}</td>
              <td>${esc(r.member_name || "—")}</td>
              <td>${esc(r.policy_status)}</td>
              <td class="mono">${esc(money(r.claim_cents))}</td>
              <td class="mono">${esc(money(r.paid_cents))}</td>
              <td class="${r.agrees ? "ok" : "break"}">${r.agrees ? "agrees" : "break"}</td>
            </tr>`).join("")}
        </tbody>
      </table>
    </div>`;
}

async function renderIngest() {
  const rows = await api("/api/ingest-log");
  view.innerHTML = `
    <div class="table-wrap">
      <table>
        <thead><tr><th>When</th><th>Source</th><th>Id</th><th>Result</th><th>Detail</th></tr></thead>
        <tbody>
          ${rows.map((r) => `<tr><td class="mono">${esc(r.at)}</td><td>${esc(r.source)}</td><td class="mono">${esc(r.external_id)}</td><td>${esc(r.result)}</td><td>${esc(r.detail)}</td></tr>`).join("")}
        </tbody>
      </table>
    </div>`;
}

function gateRow(name, value, gate, pass) {
  return `<div class="gate"><span>${esc(name)}</span><span class="mono">${esc(value)}</span><span class="${pass ? "pass" : "fail"}">${pass ? "pass" : "fail"} · gate ${esc(gate)}</span></div>`;
}

async function renderEvals() {
  view.innerHTML = `<div class="panel"><button class="primary" id="run" type="button">Run eval gates</button><div id="out"></div></div>`;
  document.getElementById("run").onclick = async () => {
    const result = await api("/api/evals/run", { method: "POST" });
    const gates = result.gates || {};
    document.getElementById("out").innerHTML = `
      <p class="${result.passed ? "pass" : "fail"}">${result.passed ? "All gates passed" : "One or more gates failed"}</p>
      ${gateRow("Agent recommendations", result.agent_recommendation_accuracy, gates.agent_recommendation_accuracy, result.agent_recommendation_accuracy >= gates.agent_recommendation_accuracy)}
      ${gateRow("Webhook idempotent", result.webhook_idempotent, "true", result.webhook_idempotent === true)}
      ${gateRow("Amount mismatches found", (result.recon || {}).amount_mismatch, "≥ 1", ((result.recon || {}).amount_mismatch || 0) >= 1)}
      ${gateRow("Missing payments found", (result.recon || {}).missing_payment, "≥ 1", ((result.recon || {}).missing_payment || 0) >= 1)}`;
  };
}

async function renderAudit() {
  const rows = await api("/api/audit");
  view.innerHTML = `
    <div class="table-wrap">
      <table>
        <thead><tr><th>When</th><th>Actor</th><th>Action</th><th>Entity</th><th>Detail</th></tr></thead>
        <tbody>
          ${rows.map((r) => `<tr><td class="mono">${esc(r.at)}</td><td>${esc(r.actor)}</td><td>${esc(r.action)}</td><td>${esc(r.entity)} ${esc(r.entity_id)}</td><td>${esc(r.detail)}</td></tr>`).join("")}
        </tbody>
      </table>
    </div>`;
}

async function show(name) {
  showBanner("");
  document.querySelectorAll("nav button").forEach((b) => b.classList.toggle("active", b.dataset.view === name));
  title.textContent = copy[name][0];
  subtitle.textContent = copy[name][1];
  view.innerHTML = `<div class="panel muted">Loading</div>`;
  const renderers = {
    exceptions: renderExceptions,
    books: renderBooks,
    ingest: renderIngest,
    evals: renderEvals,
    audit: renderAudit,
  };
  try {
    await renderers[name]();
    await loadMetrics();
  } catch (err) {
    showBanner(err.message || "Could not load this view");
    view.innerHTML = `<div class="panel empty">The desk could not load this view</div>`;
  }
}

document.querySelectorAll("nav button").forEach((btn) => {
  btn.addEventListener("click", () => show(btn.dataset.view));
});

show("exceptions");
