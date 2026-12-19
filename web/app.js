const view = document.getElementById("view");
const title = document.getElementById("title");
const subtitle = document.getElementById("subtitle");
const metricsEl = document.getElementById("metrics");

const copy = {
  exceptions: ["Exceptions", "Claims where PolicyAdmin, ClaimsCore, and BankLedger do not agree."],
  ingest: ["Ingest", "Retries, duplicate webhooks, and the last recon run."],
  evals: ["Evals", "Release gates for recon coverage, agent recommendations, and webhook idempotency."],
  audit: ["Audit", "Who investigated or decided an exception."],
};

function esc(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

async function api(path, options) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || res.statusText);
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

async function renderExceptions() {
  const rows = await api("/api/exceptions");
  view.innerHTML = `
    <div class="row-actions" style="margin-bottom:16px">
      <button class="secondary" id="recon">Run recon</button>
    </div>
    <table>
      <thead><tr><th>Exception</th><th>Claim</th><th>Kind</th><th>Severity</th><th>Detail</th><th>Recommendation</th></tr></thead>
      <tbody>
        ${rows.map((r) => `
          <tr data-id="${esc(r.id)}">
            <td class="mono">${esc(r.id)}</td>
            <td class="mono">${esc(r.claim_id)}</td>
            <td>${esc(r.kind)}</td>
            <td class="${esc(r.severity)}">${esc(r.severity)}</td>
            <td>${esc(r.detail)}</td>
            <td>${esc(r.recommendation || "—")}</td>
          </tr>`).join("")}
      </tbody>
    </table>`;
  document.getElementById("recon").onclick = async () => {
    await api("/api/recon/run", { method: "POST" });
    renderExceptions();
    loadMetrics();
  };
  view.querySelectorAll("tr[data-id]").forEach((row) => {
    row.addEventListener("click", () => renderException(row.dataset.id));
  });
}

async function renderException(id) {
  const item = await api(`/api/exceptions/${id}`);
  title.textContent = item.claim_id;
  subtitle.textContent = item.kind.replaceAll("_", " ");
  view.innerHTML = `
    <div class="row-actions" style="margin-bottom:16px">
      <button class="secondary" id="back">Back to exceptions</button>
      <button class="primary" id="investigate">Investigate</button>
    </div>
    <div class="grid">
      <div class="panel">
        <div class="mono">${esc(item.id)}</div>
        <p>${esc(item.detail)}</p>
        <p>Recommendation: <strong>${esc(item.recommendation || "not run")}</strong></p>
        <pre class="mono">${esc(JSON.stringify(item.evidence || [], null, 2))}</pre>
      </div>
      <div class="panel">
        <strong>Human decision</strong>
        <p>The investigator cannot pay or reverse a claim.</p>
        <label>Actor</label>
        <input id="actor" value="L. Cho" />
        <label>Notes</label>
        <textarea id="notes" rows="4"></textarea>
        <div class="row-actions">
          <button class="primary" data-decision="accept">Accept recommendation</button>
          <button class="secondary" data-decision="reject">Reject</button>
          <button class="secondary" data-decision="escalate">Escalate</button>
        </div>
        <p id="msg"></p>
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
        document.getElementById("msg").textContent = "Investigate the exception before deciding.";
      }
    };
  });
}

async function renderIngest() {
  const rows = await api("/api/ingest-log");
  view.innerHTML = `
    <table>
      <thead><tr><th>When</th><th>Source</th><th>Id</th><th>Result</th><th>Detail</th></tr></thead>
      <tbody>
        ${rows.map((r) => `<tr><td class="mono">${esc(r.at)}</td><td>${esc(r.source)}</td><td class="mono">${esc(r.external_id)}</td><td>${esc(r.result)}</td><td>${esc(r.detail)}</td></tr>`).join("")}
      </tbody>
    </table>`;
}

async function renderEvals() {
  view.innerHTML = `<div class="panel"><button class="primary" id="run">Run eval gates</button><pre id="out" class="mono"></pre></div>`;
  document.getElementById("run").onclick = async () => {
    const result = await api("/api/evals/run", { method: "POST" });
    document.getElementById("out").textContent = JSON.stringify(result, null, 2);
  };
}

async function renderAudit() {
  const rows = await api("/api/audit");
  view.innerHTML = `
    <table>
      <thead><tr><th>When</th><th>Actor</th><th>Action</th><th>Entity</th><th>Detail</th></tr></thead>
      <tbody>
        ${rows.map((r) => `<tr><td class="mono">${esc(r.at)}</td><td>${esc(r.actor)}</td><td>${esc(r.action)}</td><td>${esc(r.entity)} ${esc(r.entity_id)}</td><td>${esc(r.detail)}</td></tr>`).join("")}
      </tbody>
    </table>`;
}

async function show(name) {
  document.querySelectorAll("nav button").forEach((b) => b.classList.toggle("active", b.dataset.view === name));
  title.textContent = copy[name][0];
  subtitle.textContent = copy[name][1];
  const renderers = { exceptions: renderExceptions, ingest: renderIngest, evals: renderEvals, audit: renderAudit };
  await renderers[name]();
  await loadMetrics();
}

document.querySelectorAll("nav button").forEach((btn) => {
  btn.addEventListener("click", () => show(btn.dataset.view));
});

show("exceptions");
