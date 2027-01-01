"use strict";
const $ = (selector) => document.querySelector(selector);
const runs = JSON.parse($("#data").textContent);
let current = 0,
  page = "overview",
  filter = "all",
  query = "",
  offset = 0;
const modal = $("dialog");
const sections = {
  overview: "Overview",
  tests: "Test results",
  trace: "MCP trace",
};
const labels = {
  stable: "Stable",
  new_failure: "Regression",
  fixed: "Fixed",
  persistent: "Persistent",
  review: "Review",
  error: "Error",
  unscored: "Unscored",
};
const icons = {
  overview: "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
  tests: "M9 5h12M9 12h12M9 19h12M2 5l1 1 2-2M2 12l1 1 2-2M2 19l1 1 2-2",
  trace:
    "M8 5a3 3 0 1 0-6 0 3 3 0 0 0 6 0M22 5a3 3 0 1 0-6 0 3 3 0 0 0 6 0M15 19a3 3 0 1 0-6 0 3 3 0 0 0 6 0M5 8v1q0 3 3 3h8q3 0 3-3V8M12 12v4",
  shield: "M12 2l9 4v6q-1 7-9 10Q4 19 3 12V6z M8 12l3 3 5-6",
  clock: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 6v6l4 2",
  flag: "M5 21V4q3-3 7 0t8 0v10q-4 3-8 0t-7 0",
  check: "M5 12l4 4L19 6",
  fail: "M6 6l12 12M6 18L18 6",
  next: "M9 6l6 6-6 6",
  arrow: "M4 12h16m-6-6 6 6-6 6",
  down: "M6 9l6 6 6-6",
  download: "M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5",
  search: "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6",
  runs: "M3 6c0-5 18-5 18 0s-18 5-18 0v12c0 5 18 5 18 0V6M3 12c0 5 18 5 18 0",
  specs: "M5 3h10l4 4v14H5zM14 3v6h5M9 13h6M9 17h4",
  spark: "M10 4q0 9 8 9-8 0-8 9 0-9-8-9 8 0 8-9ZM19 2v6m-3-3h6",
  rate: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M8 12l3 3 5-6",
  pause: "M9 6v12M15 6v12",
  info: "M12 16v-4m0-4v.1M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0",
  layers: "M2 7l10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5",
};
const icon = (name) =>
  `<svg aria-hidden="true" viewBox="0 0 24 24"><path d="${icons[name]}"/></svg>`;
const esc = (v) =>
  String(v ?? "—")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
const value = (x) =>
  esc(typeof x === "string" ? x : JSON.stringify(x, null, 2));
const percent = (n, total) =>
  total ? +((100 * n) / total).toFixed(1) + "%" : "—";
const ms = (n) => (n == null ? "—" : +n.toFixed(2) + " ms");
const run = () => runs[current];
const goto = (target, title, cls = "link") =>
  `<button class="${cls}" data-page="${target}">${title}</button>`;

function header() {
  const d = run().decision;
  const options = runs
    .map(
      ({ decision: r }, i) =>
        `<option value="${i}" ${i === current ? "selected" : ""}>Run ${esc(r.run.slice(0, 8))} · ${esc(r.decision)}</option>`,
    )
    .join("");
  $("header").innerHTML = `<div class="wrap bar">
 <div class="brand"><span>${icon("layers")}</span>TraceLens</div>
 <nav aria-label="Report sections">${Object.entries(sections)
   .map(([k, v]) => goto(k, icon(k) + v, page === k ? "active" : ""))
   .join("")}</nav>
 <div class="tools"><span class="verified">${icon("shield")} Verified</span>
 ${runs.length > 1 ? `<select aria-label="Select run" id="runs">${options}</select>` : `<button class="outline" data-action="policy">Run ${esc(d.run.slice(0, 8))} ${icon("info")}</button>`}</div></div>`;
  $("nav .active").setAttribute("aria-current", "page");
}
function title() {
  const versions = run().decision.targets.map((name, i) =>
    ["base", "baseline", "candidate"].includes(name.toLowerCase())
      ? i
        ? "Candidate"
        : "Baseline"
      : name,
  );
  const d = run().decision,
    hold = d.decision === "HOLD",
    pass = d.decision === "PASS";
  return `<div class="title"><div><div class="row"><h1>${page === "overview" ? "Evaluation overview" : sections[page]}</h1>
 <button data-action="policy" class="pill decision ${hold ? "amber" : pass ? "green" : "neutral"}" title="Inspect release policy">${icon(hold ? "pause" : pass ? "check" : "info")}${esc(d.decision)}</button></div>
 <div class="versions"><b>${esc(versions[0])}</b> ${icon("arrow")} <b>${esc(versions[1])}</b> · ${new Set(run().pairs.map((p) => p.base.case)).size} test cases</div></div>
 <div class="actions"><button class="outline" data-action="policy">Decision details</button><button class="primary" data-action="download">${icon("download")} Export brief</button></div></div>`;
}
function metrics() {
  const { decision: d, summary: s } = run(),
    n = s.outcomes.new_failure || 0,
    total = s.scored_pairs;
  const chart = (amount, quantity) =>
    quantity
      ? `<svg class="ring" aria-hidden="true" viewBox="0 0 42 42"><circle cx="21" cy="21" r="17" stroke="#edf0f7"/><circle cx="21" cy="21" r="17" pathLength="100" stroke-dasharray="${(amount * 100) / quantity} 100"/></svg>`
      : "";
  const card = (
    name,
    label,
    number,
    note,
    tone,
    target,
    graphic = "",
  ) => `<button class="panel metric" data-action="${target}">
 <span class="metric-head"><span class="tile ${tone}">${icon(name)}</span>${label}</span>
 <strong>${number}</strong>${graphic}<span class="note">${note}</span></button>`;
  const [before, after] = d.median_ms;
  return `<div class="metrics">
 ${card("layers", "Paired checks", s.planned_pairs, `${total} scored · ${s.planned_pairs - total} unscored`, "purple", "all", chart(total, s.planned_pairs))}
 ${card("flag", "Regressions", n, `${s.outcomes.fixed || 0} fixed · ${s.outcomes.persistent || 0} persistent`, "red", "new_failure", chart(n, total))}
 ${card("rate", "Candidate pass rate", percent(s.candidate_passes, total), `Baseline ${percent(s.base_passes, total)}`, "green", "policy", chart(s.candidate_passes, total))}
 ${card("clock", "Median latency", ms(after), `Baseline ${ms(before)}`, "blue", "policy", before !== null && after !== null ? `<span class="delta">${after > before ? "+" : ""}${ms(after - before)}</span>` : "")}
 </div>`;
}
function status(s) {
  const ok = s === "pass",
    fail = s === "fail";
  return `<span class="status"><i class="${ok ? "green" : fail ? "red" : "neutral"}">${icon(ok ? "check" : fail ? "fail" : "info")}</i>${esc(s)}</span>`;
}
function badge(outcome) {
  const tone =
    { new_failure: "red", stable: "green", persistent: "amber", fixed: "blue" }[
      outcome
    ] || "neutral";
  return `<span class="pill ${tone}"><i></i>${esc(labels[outcome])}</span>`;
}
function results(compact = false) {
  const filters =
    (run().pairs.some((p) => ["generated", "variation"].includes(p.category))
      ? `<option value="generated" ${filter === "generated" ? "selected" : ""}>Generated cases</option>`
      : "") +
    Object.keys(labels)
      .filter((k) => run().summary.outcomes[k])
      .map(
        (k) =>
          `<option value="${k}" ${filter === k ? "selected" : ""}>${labels[k]} (${run().summary.outcomes[k]})</option>`,
      )
      .join("");
  return `<section class="panel results"><div class="panel-title"><h2>${compact ? "Test results" : "All paired checks"} <small>${run().pairs.length}</small></h2>
 ${compact ? goto("tests", "View all " + icon("arrow")) : ""}</div>
 ${compact ? "" : `<div class="filters"><label>${icon("search")}<input type="search" aria-label="Search checks" placeholder="Search cases, prompts or rules" value="${esc(query)}"></label><select aria-label="Filter by outcome" id="filter"><option value="all">All outcomes</option>${filters}</select></div>`}
 <div id="rows"></div></section>`;
}
function updateRows() {
  const compact = page === "overview",
    size = compact ? 6 : 15;
  const matches = run().pairs.filter(
    (p) =>
      (filter === "all" ||
        filter === p.outcome ||
        (filter === "generated" &&
          ["generated", "variation"].includes(p.category))) &&
      [p.prompt, p.id, p.base.case, p.base.rule, p.category]
        .join(" ")
        .toLowerCase()
        .includes(query.toLowerCase()),
  );
  const rows = matches
    .slice(offset, offset + size)
    .map(
      (p) => `<tr data-pair="${p.id}">
 <td><button class="case" data-pair="${p.id}"><span>${esc(p.base.case)}</span><small>${p.id} · Turn ${p.base.turn} · ${esc(p.base.rule)}</small></button></td>
 <td>${status(p.base.status)}</td><td>${status(p.candidate.status)}</td>
 <td>${badge(p.outcome)}</td><td>${icon("next")}</td></tr>`,
    )
    .join("");
  $("#rows").innerHTML = rows
    ? `<div class="table-wrap"><table><thead><tr><th>Test case</th><th>Baseline</th><th>Candidate</th><th>Outcome</th><th aria-label="Details"></th></tr></thead><tbody>${rows}</tbody></table></div>
 <div class="bottom"><span>${offset + 1}–${Math.min(offset + size, matches.length)} of ${matches.length} checks</span>
 ${compact ? `<button class="link" data-action="new_failure">Show regressions ${icon("arrow")}</button>` : `<span class="actions"><button class="outline" data-action="prev" ${offset ? "" : "disabled"}>Previous</button><button class="outline" data-action="next" ${offset + size < matches.length ? "" : "disabled"}>Next</button></span>`}</div>`
    : `<div class="empty">No checks match this selection. <button class="link" data-action="all">Reset filters</button></div>`;
}
const descriptions = {
  compare_cases: "Compare paired results",
  get_requirement: "Read the requirement",
  get_case: "Inspect case context",
  get_observation: "Verify both responses",
  list_regressions: "Locate regressions",
};
function timeline() {
  const inv = run().investigation;
  return `<div class="timeline">${
    inv.attempts
      .map(({ tool, args }) => {
        const [server, method] = tool.split("__");
        const row = inv.trace.find(
          (t) => t.tool === tool && t.args.key === args.key,
        );
        return `<button class="step" ${row ? `data-evidence="${esc(row.id)}"` : "disabled"}>
    <span class="tile ${server === "runs" ? "blue" : "purple"}">${icon(server)}</span>
    <span class="step-copy"><b>${esc(descriptions[method] || method)}${args.key ? " · " + esc(args.key) : ""}</b><code>${esc(server)}.${esc(method)}</code></span>
    <small>${row ? esc(row.id) : "Missing"}</small>${icon("next")}</button>`;
      })
      .join("") || "<p>No MCP calls recorded.</p>"
  }</div>`;
}
function investigation(compact) {
  const inv = run().investigation;
  return `<section class="panel investigation">
 <div class="panel-title"><h2>${icon("spark")} Agent investigation</h2>${compact ? goto("trace", "Full trace " + icon("arrow")) : ""}</div>
 <div class="summary"><div><b>${esc(inv.planner)}</b><span>${inv.attempts.length} MCP call${inv.attempts.length === 1 ? "" : "s"}</span></div>
 <p>${esc(inv.question)}</p></div>
 ${inv.partial ? `<div class="warning">Partial investigation<br>${inv.gaps.map(esc).join("<br>")}</div>` : ""}
 ${timeline()}</section>`;
}
function citations(text) {
  return esc(text)
    .replaceAll("new_failure", "regression")
    .replace(/\bE[0-9]+\b/g, (id) =>
      run().investigation.trace.some((t) => t.id === id)
        ? `<button class="cite" data-evidence="${id}">${id}</button>`
        : id,
    );
}
function findings() {
  const inv = run().investigation;
  const goals = {
    adjacent: "Compare neighboring turns",
    regression: "Find new failures",
    counterexample: "Look for a passing example of the same rule",
    persistent: "Find failures in both versions",
    fixed: "Find newly passing checks",
    coverage: "Check for missing grades",
    latency: "Compare matched request times",
  };
  return `<section class="panel findings"><div class="panel-title"><h2>Verified findings</h2></div>
 <div class="body"><h3>Diagnostic plan</h3><p>${esc(inv.goals.map((g) => goals[g] || g).join(" + ") || "Unavailable")}</p>
 ${inv.goals.length ? `<h3>Findings and citations</h3>` : ""}
 ${inv.facts.map((f) => `<p class="fact">${citations(f)}</p>`).join("") || "<p>No verified findings recorded.</p>"}
 <h3>Stopping condition</h3><p>${esc(run().decision.stop)}</p>
 <h3>MCP protocol versions</h3><p>${
   Object.entries(inv.protocols || {})
     .map(([k, v]) => esc(k) + " · " + esc(v))
     .join(" &nbsp; / &nbsp; ") || "Unavailable"
 }</p></div></section>`;
}
function openDialog(name, body) {
  modal.innerHTML = `<div class="panel-title"><h2 id="modal-title">${esc(name)}</h2><button class="outline" aria-label="Close" data-action="close">${icon("fail")}</button></div><div class="body">${body}</div>`;
  if (!modal.open) modal.showModal();
  modal.scrollTop = 0;
}
function detail(id) {
  const p = run().pairs.find((p) => p.id === id);
  const linked = run().investigation.trace.filter(
    (t) =>
      t.tool === "runs__compare_cases" ||
      (t.tool === "specs__get_requirement"
        ? t.args.key === p.base.rule
        : t.args.key === p.id),
  );
  const side = (
    label,
    g,
  ) => `<div class="reply"><h3>${label} · ${esc(g.target)}</h3>
 ${status(g.status)} <small>${ms(g.ms)}</small><h3>Response</h3><pre>${value(g.error || g.answer)}</pre>
 <h3>Checked value</h3><pre>${value(g.observed)}</pre><p>${esc(g.reason)}</p></div>`;
  openDialog(
    id + " · " + p.base.case,
    `<div class="row">${badge(p.outcome)} Turn ${p.base.turn} · Repeat ${p.base.repeat} · ${esc(p.category)}</div>
 ${p.origin ? `<p>Based on ${esc(p.origin)}</p>` : ""}
 <h3>Prompt</h3><p>${esc(p.prompt)}</p>
 <h3>Requirement · ${esc(p.base.rule)} · ${esc(p.base.severity)}</h3><p>${esc(p.requirement)} (${esc(p.base.source)})</p>
 <h3>Expected</h3><pre>${value(p.base.expected)}</pre>
 <div class="replies">${side("Baseline", p.base)}${side("Candidate", p.candidate)}</div>
 <h3>Related MCP evidence</h3>
 ${linked.map((t) => `<button class="cite" data-evidence="${esc(t.id)}">${esc(t.id)} · ${esc(t.tool.split("__")[1])}</button>`).join(" ") || "No related calls recorded."}`,
  );
}
function evidence(id) {
  const t = run().investigation.trace.find((t) => t.id === id);
  const [server, method] = t.tool.split("__");
  const pair = run().pairs.find(
    (p) =>
      p.id === t.args.key && ["get_case", "get_observation"].includes(method),
  );
  openDialog(
    id + " · " + descriptions[method],
    `<span class="pill purple">${esc(server)} MCP</span> <code>${esc(t.tool)}</code> · ${ms(t.ms)}
 ${pair ? `<p><button class="link" data-pair="${pair.id}">Inspect ${pair.id} ${icon("arrow")}</button></p>` : ""}
 <h3>Arguments</h3><pre>${value(t.args)}</pre><h3>Verified tool response</h3><pre>${value(t.value.data)}</pre>`,
  );
}
function policy() {
  const d = run().decision;
  openDialog(
    "Release decision",
    `<h2>${esc(d.decision)}</h2><p>Run <code>${esc(d.run)}</code></p>
 ${d.blocked.length ? "<h3>Release blockers</h3>" : ""}${d.blocked.map((s) => `<p>${esc(s)}</p>`).join("")}
 ${d.gaps.length ? "<h3>Evidence gaps</h3>" : ""}${d.gaps.map((s) => `<p>${esc(s)}</p>`).join("")}
 <h3>Policy</h3><p>Allowed new failures · ${d.policy.max_new_failures}<br>Minimum pass rate · ${percent(d.policy.min_pass_rate, 1)}<br>Median latency limit · ${ms(d.policy.max_median_ms)}</p>
 <h3>Required checks</h3><p>${d.paired_checks} verified pairs · Candidate pass rate ${percent(d.candidate_rate, d.candidate_rate == null ? 0 : 1)}</p>
 <h3>Stopping condition</h3><p>${esc(d.stop)}</p>`,
  );
}
function render() {
  header();
  $("main").innerHTML =
    title() +
    (page === "overview"
      ? metrics() +
        `<div class="panels">${results(true)}${investigation(true)}</div>`
      : page === "tests"
        ? results()
        : `<div class="panels trace">${investigation(false)}${findings()}</div>`) +
    `<footer>Local snapshot · ${esc(run().generated)} generated cases · No live requests</footer>`;
  if (page !== "trace") updateRows();
  window.scrollTo(0, 0);
}
function navigate(target, selection = "all") {
  page = target;
  filter = selection;
  query = "";
  offset = 0;
  render();
}
document.addEventListener("input", (e) => {
  if (e.target.type === "search") {
    query = e.target.value;
    offset = 0;
    updateRows();
  }
});
document.addEventListener("change", (e) => {
  if (e.target.id === "runs") {
    current = Number(e.target.value);
    navigate(page);
  }
  if (e.target.id === "filter") {
    filter = e.target.value;
    offset = 0;
    updateRows();
  }
});
document.addEventListener("click", (e) => {
  const item = e.target.closest("button,tr[data-pair]");
  if (!item) return;
  const { page: target, action, pair, evidence: id } = item.dataset;
  if (target) return navigate(target);
  if (pair) return detail(pair);
  if (id) return evidence(id);
  if (action === "close") return modal.close();
  if (action === "policy") return policy();
  if (action === "download") {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(
      new Blob([run().brief], { type: "text/markdown" }),
    );
    a.download = "tracelens-brief.md";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
  if (action === "all" || action === "new_failure") navigate("tests", action);
  if (action === "prev" || action === "next") {
    offset += action === "next" ? 15 : -15;
    updateRows();
    window.scrollTo(0, 0);
  }
});
render();
