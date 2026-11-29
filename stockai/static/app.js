/* Fortuna Capital HQ. Same structure as Fortuna HQ (e-com): office with desks around one brain, departments in the
   side menu, Brain section for everything the team knows and how it gets better. All data from /api/state. */
let S = null, page = "office", sub = "", LOGIC = null, verCache = {};
const $ = s => document.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const pct = (x, d = 1) => x == null ? "–" : (x >= 0 ? "+" : "") + (x * 100).toFixed(d) + "%";
const pc0 = x => x == null ? "–" : (x * 100).toFixed(1) + "%";
const num = (x, d = 2) => x == null ? "–" : (+x).toFixed(d);
const money = x => x == null ? "–" : (+x).toLocaleString("en", {maximumFractionDigits: 0});
const cls = x => x > 0 ? "pos" : x < 0 ? "neg" : "";
const ago = t => { if (!t) return "–"; const s = Date.now() / 1000 - t; return s < 0 ? "soon" : s < 3600 ? Math.max(1, s / 60 | 0) + "m ago" : s < 86400 ? (s / 3600 | 0) + "h ago" : (s / 86400 | 0) + "d ago"; };
const sig = v => { v = +v || 0; const a = Math.min(1, Math.abs(v)); return `<span class="sigc" style="background:${v >= 0 ? `rgba(79,209,197,${.1 + a * .45})` : `rgba(255,122,92,${.1 + a * .45})`}">${(v >= 0 ? "+" : "") + v.toFixed(2)}</span>`; };
const sp = (s, t) => `<span class="statp ${esc(s)}">${esc(t || s)}</span>`;

const AGENT_INFO = {
  "orchestrator": ["Atlas", "Runs the cycle and decides what may execute."],
  "reviewer": ["Sage", "Judges predictions, retrains the brain, reflects and learns from online sources."],
  "news-scout": ["Iris", "Reads the news per stock: tone and ESG controversies."],
  "esg-analyst": ["Verde", "Guards the sustainable universe; penalises controversies."],
  "quant-analyst": ["Vector", "Momentum, trend, volatility, drawdown; scores every stock."],
  "portfolio-manager": ["Aurelia", "Builds the target portfolio and proposes orders."],
  "risk-manager": ["Sentinel", "Veto: position, sector, cash, stop loss, ESG, data age."],
  "trader": ["Swift", "Sends approved orders; live money only with your yes."]};
const OFFICE_ROOMS = [
  {k: "command", n: "Command", link: "#overview", agents: ["orchestrator", "reviewer"], holo: "rings"},
  {k: "research", n: "Research desk", link: "#research", agents: ["news-scout", "esg-analyst"], holo: "globe"},
  {k: "analysis", n: "Analysis", link: "#analysis", agents: ["quant-analyst"], holo: "wave"},
  {k: "portfolio", n: "Portfolio", link: "#portfolio", agents: ["portfolio-manager"], holo: "diamond"},
  {k: "risk", n: "Risk", link: "#risk", agents: ["risk-manager"], holo: "tiles"},
  {k: "trading", n: "Trading desk", link: "#trading", agents: ["trader"], holo: "frames"}];

const NAV = [
  ["Office"], ["office", "Office"], ["overview", "Overview"], ["inbox", "Inbox", () => S && S.inbox.length + S.improvements.filter(i => i.status === "proposed").length],
  ["Departments"], ["research", "Research desk"], ["analysis", "Analysis"], ["portfolio", "Portfolio"], ["risk", "Risk"],
  ["trading", "Trading desk", () => S && S.inbox.length],
  ["Brain"], ["brain", "Team brain"], ["logic", "Logic"], ["versions", "Brain versions"],
  ["improvements", "Improvements", () => S && S.improvements.filter(i => i.status === "proposed").length],
  ["reflections", "Reflections"], ["knowledge", "Knowledge base", () => S && S.knowledge.items.filter(i => i.status === "new" && i.tags.length).length],
  ["backtest", "Backtest"],
  ["Operate"], ["agents", "Agents"], ["work", "Agent work"], ["activity", "Activity"]];

const PGMETA = `<span class="pgmeta"><span class="loaded"></span><button type="button" onclick="refresh()">↻ Refresh</button><a href="#office">← Office</a></span>`;
const head = (crumb, title, subt) => `<div class="pghead"><div class="crumbrow"><span class="lab">${crumb}</span>${PGMETA}</div><h1>${title}</h1>${subt ? `<p>${subt}</p>` : ""}</div>`;
const tabs = (pg, views, cur) => `<nav class="vtabs" aria-label="Views">${views.map(([k, l, c]) => `<a href="#${pg}/${k}" class="${k === cur ? "on" : ""}">${esc(l)}${c ? ` <i class="vc">${c}</i>` : ""}</a>`).join("")}</nav>`;
const kpi = (l, v, m) => `<div class="kpx"><span class="lab">${l}</span><b>${v}</b><span class="mini">${m || ""}</span></div>`;
const empty = t => `<div class="empty-big">${t}</div>`;
const card = (title, body, extra = "") => `<div class="cardx"${extra}>${title ? `<span class="lab">${title}</span>` : ""}${body}</div>`;

function nav() {
  $("#nav").innerHTML = NAV.map(n => n.length === 1 ? `<div class="ng">${n[0]}</div>`
    : `<a href="#${n[0]}" class="${page === n[0] ? "on" : ""}">${n[1]} <span class="cnt">${(n[2] && n[2]()) || ""}</span></a>`).join("");
}
async function api(u, body) {
  const r = await fetch(u, {method: body === undefined ? "GET" : "POST", headers: {"Content-Type": "application/json"}, body: body === undefined ? undefined : JSON.stringify(body)});
  if (r.status === 401) { loginForm(); throw new Error("sign in"); }
  return r.json();
}
function toast(t, bad) { const el = document.createElement("div"); el.className = "toast"; el.textContent = t; if (bad) el.style.borderColor = "var(--bad)"; $("#toasts").append(el); setTimeout(() => el.remove(), 4000); }
async function act(u, msg, body) { try { const r = await api(u, body ?? {}); if (r.ok === false) toast(r.error || "Did not work", true); else if (msg) toast(msg); } catch (e) { return; } setTimeout(refresh, 500); }
async function refresh() { try { S = await api("/api/state"); render(); } catch (e) { } }

function loginForm() {
  $("#officeWrap").hidden = true; $("#pageWrap").hidden = false;
  if ($("#pw")) return;
  $("#page").innerHTML = `<div class="cardx" style="max-width:380px;margin:12vh auto;text-align:center"><span class="lab">Fortuna Capital</span><h2>Sign in</h2>
   <form onsubmit="login(event)"><input id="pw" type="password" autocomplete="current-password" placeholder="Password" style="margin:8px 0 12px"><button class="primary" style="width:100%">Enter</button><div id="lerr" class="mini neg" style="margin-top:8px"></div></form></div>`;
  $("#pw").focus();
}
async function login(e) { e.preventDefault(); const r = await fetch("/api/login", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({password: $("#pw").value})}); if (r.ok) { $("#page").innerHTML = ""; refresh(); } else $("#lerr").textContent = "Wrong password"; }

function route() { const h = location.hash.slice(1) || "office"; [page, sub] = h.split("/"); sub = sub || ""; render(); }
function boot() { addEventListener("hashchange", route); route(); refresh(); setInterval(() => { if (!document.hidden) refresh(); }, 8000); }

let officeView = null;
function render() {
  nav();
  if (!S) return;
  const m = S.metrics, g = S.gate;
  $("#modeTag").textContent = (m.broker || "paper").toUpperCase();
  $("#auto").className = "auto " + (g === "auto" ? "on" : "");
  $("#auto").textContent = S.busy ? "● " + S.busy + " running" : g === "auto" ? "Autopilot on" : g === "owner" ? "Orders wait for you" : "Trading refused";
  $("#aiTag").className = "auto " + (S.ai ? "on" : "");
  $("#aiTag").textContent = S.ai ? "● Claude connected" : "Claude: no key (word lists)";
  const w = $("#storeWarn"); w.hidden = !S.storage_warning; w.textContent = S.storage_warning || "";
  const isOffice = page === "office";
  $("#officeWrap").hidden = !isOffice; $("#pageWrap").hidden = isOffice;
  if (isOffice) {
    if (!officeView) officeView = Office3D.mount($("#officePage"));
    officeView.update(officeRooms());
  } else {
    const fn = PAGES[page] || PAGES.overview;
    const keep = document.activeElement && document.activeElement.id && document.activeElement.tagName === "INPUT" ? document.activeElement.id : null;
    const val = keep ? document.activeElement.value : null;
    const html = fn();
    if (html !== render.last || page !== render.page) {   // only touch the DOM when something changed (keeps canvases, open details, scroll)
      $("#page").innerHTML = html; render.last = html; render.page = page;
      if (keep && $("#" + keep)) { $("#" + keep).value = val; $("#" + keep).focus(); }
    }
    after[page] && after[page]();
  }
  document.querySelectorAll(".loaded").forEach(el => el.textContent = "Loaded " + new Date().toTimeString().slice(0, 5));
}

function officeRooms() {
  const done = {}, cur = S.runs.find(r => r.status === "running");
  S.runs.filter(r => r.day === (S.runs[0] || {}).day).forEach(r => r.steps.forEach(s => { done[s.agent] = (done[s.agent] || 0) + 1; }));
  const prop = S.improvements.filter(i => i.status === "proposed").length;
  return OFFICE_ROOMS.map((r, i) => {
    const list = S.agents.filter(a => r.agents.includes(a.id));
    const doing = list.filter(a => a.status === "running").length;
    const need = i === 5 ? S.inbox.length : i === 0 ? S.inbox.length + prop : 0;
    const next = i === 0 && !cur ? 1 : 0;
    return {...r, list, doing, next, done: i === 0 ? Object.values(done).reduce((s, x) => s + x, 0) : list.reduce((s, a) => s + (done[a.id] || 0), 0), need, live: doing > 0};
  });
}

// ------------------------------------------------------------------------------------------------ charts
function line(series, opt = {}) {
  const W = opt.w || 760, H = opt.h || 200, all = series.flatMap(s => s.pts.map(p => p.y));
  if (!all.length) return empty("No history yet: run a cycle.");
  const n = Math.max(...series.map(s => s.pts.length)), mn = Math.min(...all), mx = Math.max(...all);
  const sx = i => 44 + i / Math.max(1, n - 1) * (W - 54), sy = y => H - 22 - (y - mn) / ((mx - mn) || 1) * (H - 36);
  const f = opt.fmt || money, first = series[0].pts;
  return `<svg class="chart" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" style="height:${H}px">
   ${[mn, (mn + mx) / 2, mx].map(v => `<line x1="44" x2="${W - 10}" y1="${sy(v)}" y2="${sy(v)}" stroke="#222A38"/><text x="2" y="${sy(v) + 3}">${f(v)}</text>`).join("")}
   ${series.map(s => `<path d="${s.pts.map((p, i) => (i ? "L" : "M") + sx(i).toFixed(1) + " " + sy(p.y).toFixed(1)).join(" ")}" fill="none" stroke="${s.c}" stroke-width="2"/>`).join("")}
   <text x="44" y="${H - 4}">${esc(first[0]?.l || "")}</text><text x="${W - 80}" y="${H - 4}">${esc(first[first.length - 1]?.l || "")}</text>
   ${series.length > 1 ? series.map((s, i) => `<rect x="${60 + i * 150}" y="4" width="10" height="3" fill="${s.c}"/><text x="${74 + i * 150}" y="9">${esc(s.name)}</text>`).join("") : ""}</svg>`;
}

// ------------------------------------------------------------------------------------------------ pages
const PAGES = {
overview() {
  const m = S.metrics, prop = S.improvements.filter(i => i.status === "proposed");
  const lastRefl = S.reflections.find(r => r.type === "daily");
  return head("Fortuna Capital / Overview", "What needs you", "The portfolio at a glance, what waits on your decision and what the team did last.")
   + `<div class="g5">${kpi("Equity", money(m.equity), "cash " + money(m.cash))}${kpi("Return", `<span class="${cls(m.return)}">${pct(m.return)}</span>`, "since " + (m.since || "–"))}
     ${kpi("Universe buy & hold", `<span class="${cls(m.benchmark)}">${pct(m.benchmark)}</span>`, "same stocks, equal weight")}
     ${kpi("Max drawdown", `<span class="neg">${pct(m.max_drawdown)}</span>`, m.trades + " trades · win " + (m.win_rate == null ? "–" : pc0(m.win_rate)))}
     ${kpi("Brain", "v" + m.brain_version, "hit rate " + (m.hit_rate == null ? "–" : pc0(m.hit_rate)) + " · " + m.samples + " judged")}</div>
   <div class="ovgrid"><div class="ovmain">
     ${card("Equity vs universe", line([{name: "portfolio", c: "#4FD1C5", pts: S.equity.map(p => ({y: p.equity, l: p.day}))}]))}
     ${lastRefl ? card("Latest reflection · " + lastRefl.day, reflDaily(lastRefl)) : ""}
   </div><div class="side">
     <div class="box"><h4>Needs you</h4>${S.inbox.length || prop.length ? `${S.inbox.length ? `<a href="#inbox">${S.inbox.length} orders wait for your yes →</a><br>` : ""}${prop.length ? `<a href="#improvements/proposed">${prop.length} improvement proposals →</a>` : ""}` : `<span class="mini">All clear.</span>`}</div>
     <div class="box"><h4>Team now</h4>${S.agents.map(a => `<div class="ev"><span class="orb ${a.status}" style="width:14px;height:14px"></span><span><b>${esc(a.name)}</b> <span class="mini">${a.status === "running" ? "working" : a.status === "blocked" ? "waits for you" : "idle"}</span><br><span class="mini">${esc(a.title || "")}</span></span></div>`).join("")}</div>
     <div class="box"><h4>Next</h4><span class="mini">Next cycle ${S.settings.autopilot ? ago(S.next_cycle).replace(" ago", "") + (S.next_cycle * 1000 < Date.now() ? " (due)" : "") : "manual"} · last review ${ago(S.last_review)} · rebalance ${S.rebalance_in ? "in " + S.rebalance_in + " trading days" : "at the next cycle"} (every ${S.settings.rebalance_days}; stop loss any day)</span>
       <div style="display:flex;gap:8px;margin-top:10px"><button class="primary" onclick="act('/api/cycle','Cycle started')" ${S.busy ? "disabled" : ""}>Run cycle</button><button onclick="act('/api/review','Review started')" ${S.busy ? "disabled" : ""}>Review & learn</button></div></div>
   </div></div>`;
},
inbox() {
  const prop = S.improvements.filter(i => i.status === "proposed");
  return head("Fortuna Capital / Inbox", "Your decisions", "Orders that need your yes (live money or autopilot off) and improvement proposals from the reviewer and the knowledge base.")
   + card("Orders (" + S.inbox.length + ")", S.inbox.length ? orderTable(S.inbox, true) : `<div class="empty">No orders waiting.</div>`)
   + card("Improvement proposals (" + prop.length + ")", prop.length ? prop.map(impCard).join("") : `<div class="empty">No proposals open.</div>`);
},
research() {
  const v = sub || "news", esgFlag = Object.entries(S.last_cycle.scores || {}).filter(([, s]) => s.controversy > 0);
  let body;
  if (v === "news") body = `<div class="fbar"><input id="nq" placeholder="Search headlines or ticker" oninput="filterNews()"></div><div id="newsList">${newsRows(S.news)}</div>`;
  else body = card("ESG screen", `<p class="mini">Excluded activities never enter the universe. A controversy in the news lowers a stock's ESG score (esg = base − 0.6 × controversy); at ${S.settings.controversy_block} or more the risk manager blocks buying.</p>`
    + `<div class="tblw"><table><tr><th>Stock</th><th>Theme</th><th>Base ESG</th><th>Controversy</th><th>ESG signal</th></tr>${Object.entries(S.last_cycle.scores || {}).sort((a, b) => b[1].controversy - a[1].controversy).map(([tk, s]) => `<tr><td><b>${tk}</b> <span class="mini">${esc(s.name)}</span></td><td class="mini">${esc(s.theme)}</td><td>${num(s.esg_base)}</td><td class="${s.controversy >= S.settings.controversy_block ? "neg" : s.controversy ? "gold" : ""}">${num(s.controversy)}</td><td>${sig(s.signals.esg)}</td></tr>`).join("")}</table></div>`);
  return head("Departments / Research desk", "What the market is saying", "Iris reads the news for every stock; Verde keeps the portfolio inside the sustainable mandate.")
   + tabs("research", [["news", "News", S.news.length], ["esg", "ESG", esgFlag.length]], v) + body;
},
analysis() {
  const sc = S.last_cycle.scores || {}, w = S.brain.weights || {}, names = Object.keys(w), held = S.account.positions || {};
  const rows = Object.entries(sc).sort((a, b) => b[1].score - a[1].score);
  return head("Departments / Analysis", "The universe, ranked", `Vector scores every stock with brain v${S.last_cycle.brain_version || "–"}: each signal against the rest of the universe (−1..1), weighted by what the brain believes now.`)
   + (rows.length ? `<div class="tblw"><table><tr><th>Stock</th><th>Sector</th><th>Score</th>${names.map(n => `<th title="weight ${pc0(w[n])}">${esc((S_LABEL()[n] || n))}<br><span class="mini">${pc0(w[n])}</span></th>`).join("")}<th>Target</th></tr>
     ${rows.map(([tk, s]) => `<tr><td><b>${tk}</b>${held[tk] ? ' <span class="pill go">held</span>' : ""}<div class="mini">${esc(s.name)}</div></td><td><span class="pill">${esc(s.sector)}</span></td><td>${sig(s.score)}</td>${names.map(n => `<td>${sig(s.signals[n] || 0)}</td>`).join("")}<td>${S.last_cycle.target?.[tk] ? pc0(S.last_cycle.target[tk]) : "–"}</td></tr>`).join("")}</table></div>` : empty("No cycle yet."));
},
portfolio() {
  const v = sub || "holdings", a = S.account, m = S.metrics, pos = Object.entries(a.positions || {}).sort((x, y) => y[1].value - x[1].value), sc = S.last_cycle.scores || {};
  let body;
  if (v === "holdings") body = pos.length ? `<div class="tblw"><table><tr><th>Stock</th><th>Theme</th><th>Value</th><th>Weight</th><th>P/L</th><th>Score now</th><th>Bought because</th></tr>${pos.map(([tk, p]) => { const s = sc[tk] || {}, pl = p.avg_cost ? p.price / p.avg_cost - 1 : 0; return `<tr><td><b>${tk}</b> <span class="mini">${esc(s.name || "")}</span></td><td class="mini">${esc(s.theme || "")}</td><td>${money(p.value)}</td><td>${pc0(p.value / m.equity)}</td><td class="${cls(pl)}">${pct(pl)}</td><td>${s.score != null ? sig(s.score) : "–"}</td><td class="mini">${thesisTxt(p.thesis)}</td></tr>`; }).join("")}</table></div>` : empty("No holdings yet.");
  else if (v === "target") body = card("Target weights from the last cycle", Object.entries(S.last_cycle.target || {}).sort((x, y) => y[1] - x[1]).map(([tk, w]) => `<div style="display:grid;grid-template-columns:80px 1fr 60px;gap:10px;align-items:center;margin:4px 0"><b>${tk}</b><div class="wbar"><i style="width:${w / S.settings.max_position * 100}%"></i></div><span class="mini">${pc0(w)}</span></div>`).join("") || `<div class="empty">No target yet.</div>`);
  else if (v === "trades") body = S.trades.length ? `<div class="tblw"><table><tr><th>Day</th><th>Trade</th><th>Value</th><th>Result</th><th>Why</th></tr>${S.trades.map(t => `<tr><td class="mini">${t.day}</td><td><b class="${t.side === "buy" ? "pos" : "neg"}">${t.side}</b> ${t.ticker}</td><td>${money(t.value)}</td><td class="${cls(t.pnl)}">${t.pnl == null ? "" : num(t.pnl)}</td><td class="mini">${esc(t.why)}</td></tr>`).join("")}</table></div>` : empty("No trades yet.");
  else body = card("Equity curve", line([{name: "equity", c: "#4FD1C5", pts: S.equity.map(p => ({y: p.equity, l: p.day}))}]));
  return head("Departments / Portfolio", "What we own and why", "Aurelia turns the ranking into a target portfolio: max " + S.settings.max_holdings + " stocks, weights by score, with every position's buy thesis kept for its post-mortem.")
   + `<div class="g5">${kpi("Equity", money(m.equity))}${kpi("Cash", money(a.cash), pc0(a.cash / (m.equity || 1)) + " of equity")}${kpi("Holdings", pos.length, "max " + S.settings.max_holdings)}${kpi("Return", `<span class="${cls(m.return)}">${pct(m.return)}</span>`, "universe " + pct(m.benchmark))}</div>`
   + tabs("portfolio", [["holdings", "Holdings", pos.length], ["target", "Target"], ["trades", "Trades", S.trades.length], ["performance", "Performance"]], v) + body;
},
risk() {
  const v = sub || "checks", o = S.last_cycle.orders || [], st = S.settings;
  const lim = [["Max per stock", pc0(st.max_position)], ["Max per sector", pc0(st.max_sector)], ["Cash buffer", pc0(st.cash_buffer)], ["Stop loss", pct(st.stop_loss)], ["Daily loss halt", pct(st.daily_loss_halt)], ["Max orders per cycle", st.max_orders_per_cycle], ["Max price age", st.max_data_age_days + " days"], ["ESG controversy block", st.controversy_block]];
  const body = v === "limits" ? `<div class="how-rules">${lim.map(([k, x]) => `<div class="how-rule"><b>${x}</b>${k}</div>`).join("")}</div>`
    : (o.length ? `<div class="tblw"><table><tr><th>Order</th><th>Verdict</th><th>Risk manager's notes</th></tr>${o.map(x => `<tr><td><b class="${x.side === "buy" ? "pos" : "neg"}">${x.side}</b> ${x.ticker} · ${money(x.amount)}</td><td>${sp(x.risk?.ok ? "done" : "failed", x.risk?.ok ? "passed" : "blocked")}</td><td class="mini">${esc((x.risk?.notes || []).join("; "))}</td></tr>`).join("")}</table></div>` : empty("No orders in the last cycle."));
  return head("Departments / Risk", "Sentinel's veto", "Every order is re-checked against the limits. Buys can be trimmed or blocked; sells always pass because they lower risk.")
   + tabs("risk", [["checks", "Last cycle's checks", o.length], ["limits", "Limits"]], v) + body;
},
trading() {
  const v = sub || "waiting";
  const body = v === "waiting" ? (S.inbox.length ? orderTable(S.inbox, true) : empty("Nothing waits for you. " + (S.gate === "auto" ? "Paper autopilot executes approved orders by itself." : "")))
    : (S.orders_history.length ? orderTable(S.orders_history, false) : empty("No owner decisions yet."));
  return head("Departments / Trading desk", "Orders", `Swift sends what the risk manager passed. Mode now: <b>${S.gate === "auto" ? "paper autopilot" : S.gate === "owner" ? "every order waits for your yes" : "refused (live keys without live_trading)"}</b>.`)
   + tabs("trading", [["waiting", "Waiting for you", S.inbox.length], ["history", "Decided", S.orders_history.length]], v) + body;
},
brain() {
  const b = S.brain, an = b.analysis || {}, v = sub || "beliefs", sigA = an.signals || {};
  let body;
  if (v === "beliefs") body = (b.beliefs || []).length ? (b.beliefs).map(x => `<div class="belief"><span class="st ${x.strength}">${x.strength}</span><div><b>${esc(x.text)}</b><span class="mini">${esc(x.area)} · ${esc(x.evidence)}${x.weight != null ? " · weight " + pc0(x.weight) : ""}</span></div></div>`).join("") : empty(`No beliefs yet: the brain needs ${S.settings.min_samples} predictions that are ${S.settings.horizon_days} days old. It has ${b.samples || 0}.`);
  else if (v === "signals") body = Object.keys(sigA).length ? `<div class="tblw"><table><tr><th>Signal</th><th>Weight</th><th>Mean IC</th><th>t-value</th><th>Periods</th><th>Verdict</th><th>Recent IC</th><th>Rising markets</th><th>Falling markets</th><th>Buy reasons (closed trades)</th></tr>${Object.entries(sigA).map(([n, a]) => { const d = S.drivers[n]; return `<tr><td><b>${esc(S_LABEL()[n] || n)}</b></td><td><div class="wbar"><i style="width:${(b.weights[n] || 0) / .4 * 100}%"></i></div><span class="mini">${pc0(b.weights[n])}</span></td><td class="${cls(a.ic)}">${num(a.ic, 3)}</td><td>${num(a.t, 1)}</td><td>${a.n}</td><td>${sp(a.verdict === "works" ? "adopted" : a.verdict === "hurts" ? "rejected" : "", a.verdict)}</td><td class="${cls(a.recent_ic)}">${num(a.recent_ic, 3)}</td><td class="${cls(a.up_ic)}">${num(a.up_ic, 3)} <span class="mini">n ${a.n_up}</span></td><td class="${cls(a.down_ic)}">${num(a.down_ic, 3)} <span class="mini">n ${a.n_down}</span></td><td class="mini">${d ? `${d.trades} trades, avg ${pct(d.avg_excess)} vs universe, right ${pc0(d.right)}` : "–"}</td></tr>`; }).join("")}</table></div><p class="mini">IC = correlation between the signal and how much each stock beat the universe ${S.settings.horizon_days} days later, measured per independent period (no overlapping days) and averaged. t ≥ 2 over at least ${S.settings.min_periods} periods = clear evidence; only then may a signal gain weight. Rising/falling columns show periods.</p>` : empty("No judged predictions yet.");
  else if (v === "sectors") body = an.sectors ? `<div class="tblw"><table><tr><th>Sector</th><th>Score IC</th><th>Hit rate</th><th>Predictions</th></tr>${Object.entries(an.sectors).sort((x, y) => (y[1].ic || 0) - (x[1].ic || 0)).map(([k, a]) => `<tr><td>${esc(k)}</td><td class="${cls(a.ic)}">${num(a.ic, 3)}</td><td>${a.hit == null ? "–" : pc0(a.hit)}</td><td>${a.n}</td></tr>`).join("")}</table></div>` : empty("No data yet.");
  else body = an.tickers ? `<div class="tblw"><table><tr><th>Stock</th><th>Hit rate</th><th>Avg vs universe</th><th>When we liked it</th><th>Predictions</th></tr>${Object.entries(an.tickers).sort((x, y) => (y[1].buy_avg_excess || -9) - (x[1].buy_avg_excess || -9)).map(([k, a]) => `<tr><td><b>${k}</b></td><td>${a.hit == null ? "–" : pc0(a.hit)}</td><td class="${cls(a.avg_excess)}">${pct(a.avg_excess)}</td><td class="${cls(a.buy_avg_excess)}">${a.buy_n ? pct(a.buy_avg_excess) + ` <span class="mini">(${a.buy_n}×)</span>` : "–"}</td><td>${a.n}</td></tr>`).join("")}</table></div>` : empty("No data yet.");
  return `<section class="brain-hero"><div><span class="lab" style="color:var(--ok)">Team brain · v${b.version} · ${b.samples || 0} judged predictions · ${an.periods || 0} independent periods</span><h1>One brain.<br>${S.agents.length} minds.</h1>
     <p>Every score is a prediction. Every prediction is judged. What the judging shows becomes a belief, and only beliefs with clear evidence change how the team trades, after a test on data they were not learned from.</p>
     <div class="chips"><span class="chip ${S.agents.some(a => a.status === "running") ? "live" : ""}">${S.agents.filter(a => a.status === "running").length} THINKING</span><span class="chip">HIT RATE ${b.hit_rate == null ? "–" : pc0(b.hit_rate)}</span><span class="chip">MODEL IC ${num(b.ic_score, 3)}</span><span class="chip gold">${S.improvements.filter(i => i.status === "adopted").length} IMPROVEMENTS ADOPTED</span><span class="chip">${S.improvements.filter(i => i.status === "rejected").length} TESTED & REJECTED</span></div></div><div class="brain" id="brainCanvas"></div></section>`
   + tabs("brain", [["beliefs", "Beliefs", (b.beliefs || []).length], ["signals", "Signals"], ["sectors", "Sectors"], ["stocks", "Stocks"]], v) + body
   + card("Lessons", (b.lessons || []).slice().reverse().slice(0, 25).map(l => `<div class="ev"><time>${esc(l.day)}</time><span>${esc(l.text)}</span></div>`).join("") || `<div class="empty">No lessons yet.</div>`);
},
logic() {
  if (!LOGIC) { api("/api/logic").then(j => { LOGIC = j; render(); }); return head("Brain / Logic", "How the team thinks", "") + `<div class="empty">Loading…</div>`; }
  const v = sub || "flow";
  let body;
  if (v === "flow") body = LOGIC.steps.map((s, i) => `<div class="flowstep"><div class="n">${i + 1}</div><div class="cardx"><span class="lab">${esc(AGENT_INFO[s.agent]?.[0] || s.agent)} · ${esc(s.agent)}</span><h3 style="margin:4px 0;font-family:var(--serif);font-weight:500">${esc(s.name)}</h3><div>${esc(s.what)}</div><code>${esc(s.formula)}</code></div></div>`).join("")
    + card("Current signal weights (brain v" + S.brain.version + ")", Object.entries(LOGIC.weights).sort((a, b) => b[1] - a[1]).map(([n, w]) => `<div style="display:grid;grid-template-columns:200px 1fr 60px;gap:10px;align-items:center;margin:4px 0"><span>${esc(LOGIC.labels[n] || n)}</span><div class="wbar"><i style="width:${w / .4 * 100}%"></i></div><span class="mini">${pc0(w)}</span></div>`).join(""));
  else if (v === "numbers") body = `<div class="tblw"><table><tr><th>Setting</th><th>Value</th><th>Group</th><th>What it does</th></tr>${LOGIC.settings.map(s => `<tr><td><code>${esc(s.key)}</code></td><td><b>${esc(JSON.stringify(s.value))}</b></td><td class="mini">${esc(s.section)}</td><td class="mini">${esc(s.note)}</td></tr>`).join("")}</table></div><p class="mini">Numbers live in <code>stockai/config.py</code>. There is no settings screen on purpose: a change goes into code, the mandate and the playbook changelog together.</p>`;
  else if (v === "rules") body = Object.entries(LOGIC.files).map(([k, t]) => card(k, `<div class="md">${esc(t)}</div>`)).join("");
  else body = Object.entries(LOGIC.souls).map(([k, t]) => card(`${AGENT_INFO[k]?.[0] || k} · ${k}`, `<div class="md">${esc(t)}</div>`)).join("");
  return head("Brain / Logic", "How the team thinks", "The whole method, read from the code and the rule files that run it: every step with its formula, every number with its reason, the mandate, the playbook and each agent's role.")
   + tabs("logic", [["flow", "How it works"], ["numbers", "Numbers", LOGIC.settings.length], ["rules", "Mandate & playbook"], ["souls", "Agent roles"]], v) + body;
},
versions() {
  const V = S.versions.slice().reverse(), sel = sub ? +sub : (V[0] || {}).version;
  const imps = S.improvements.filter(i => i.status === "adopted");
  const row = (v, i) => { const prev = S.versions.find(x => x.version === v.version - 1); const imp = imps.find(x => Math.abs(x.t - v.t) < 5);
    return `<div class="imp ${v.version === sel ? "adopted" : ""}"><div style="display:flex;gap:10px;align-items:center"><h4>v${v.version}</h4><span class="mini">${v.day}</span>${v.version === S.brain.version ? sp("adopted", "current") : ""}<span class="mini" style="margin-left:auto">hit ${v.hit_rate == null ? "–" : pc0(v.hit_rate)} · IC ${num(v.ic_score, 3)} · n ${v.samples}</span></div>
      <div>${esc(v.why)}</div>${imp ? `<div class="mini" style="margin-top:4px">Why: ${esc(imp.hypothesis)} Test: IC ${num(imp.evidence.holdout_ic_before, 3)} → ${num(imp.evidence.holdout_ic_after, 3)} on the newest ${imp.evidence.holdout_n} independent periods.${imp.followup ? ` Follow-up: ${imp.followup.held ? "held" : "did not hold"} (IC ${num(imp.followup.ic, 3)} over ${imp.followup.n} periods).` : ""}</div>` : ""}
      ${prev ? `<div class="wdiff">${Object.keys(v.weights).map(n => { const d = v.weights[n] - (prev.weights[n] || 0); return `<span>${esc(S_LABEL()[n] || n)}</span><div class="wbar"><i style="width:${v.weights[n] / .4 * 100}%"></i></div><span>${pc0(prev.weights[n])}</span><span>${pc0(v.weights[n])}</span><span class="${cls(d)}">${Math.abs(d) < .0005 ? "" : (d > 0 ? "+" : "") + (d * 100).toFixed(1)}</span>`; }).join("")}</div>` : ""}</div>`; };
  return head("Brain / Versions", "Every change of mind", "A new version exists only when a tested improvement was adopted. Each one shows what changed, why, the test it passed and whether it held afterwards.")
   + `<div class="g5">${kpi("Versions", S.versions.length)}${kpi("Now", "v" + S.brain.version)}${kpi("Adopted", imps.length)}${kpi("Rejected after test", S.improvements.filter(i => i.status === "rejected").length)}</div>`
   + card("Hit rate per version", line([{name: "hit rate", c: "#8E7CFF", pts: S.versions.filter(v => v.hit_rate != null).map(v => ({y: v.hit_rate, l: "v" + v.version}))}], {fmt: pc0, h: 170}))
   + V.map(row).join("");
},
improvements() {
  const v = sub || "all", L = S.improvements.filter(i => v === "all" || i.status === v);
  const c = k => S.improvements.filter(i => i.status === k).length;
  return head("Brain / Improvements", "Improvement moments", "Every attempt to get better: from the brain's own analysis, the weekly reflection or the knowledge base. Each is tested or decided, and kept, also when it failed, so it is not retried blindly.")
   + tabs("improvements", [["all", "All", S.improvements.length], ["adopted", "Adopted", c("adopted")], ["rejected", "Rejected", c("rejected")], ["proposed", "Proposed", c("proposed")], ["approved", "Approved", c("approved")], ["dismissed", "Dismissed", c("dismissed")]], v)
   + (L.length ? L.map(impCard).join("") : empty("Nothing here yet."));
},
reflections() {
  const v = sub || "trades", R = S.reflections;
  let body;
  if (v === "trades") { const T = R.filter(r => r.type === "trade"); body = T.length ? `<div class="tblw"><table><tr><th>Closed</th><th>Stock</th><th>Held</th><th>Return</th><th>vs universe</th><th>Thesis</th><th>Lesson</th></tr>${T.map(r => `<tr><td class="mini">${r.day}</td><td><b>${r.ticker}</b></td><td>${r.days}d</td><td class="${cls(r.return)}">${pct(r.return)}</td><td class="${cls(r.excess)}">${pct(r.excess)}</td><td>${sp(r.verdict)}</td><td class="mini">${esc(r.lesson)}</td></tr>`).join("")}</table></div>` : empty("No closed positions yet."); }
  else if (v === "daily") body = R.filter(r => r.type === "daily").map(r => card(r.day, reflDaily(r))).join("") || empty("No daily reflection yet: it is written at the first review of a day.");
  else if (v === "weekly") body = R.filter(r => r.type === "weekly").map(r => card(r.day + " · by " + r.by, `<p>${esc(r.summary)}</p>${(r.lessons || []).map(l => `<div class="ev"><span>• ${esc(l)}</span></div>`).join("")}${r.proposals?.length ? `<p class="mini"><a href="#improvements/proposed">${r.proposals.length} proposals →</a></p>` : ""}`)).join("") || empty("No weekly reflection yet.");
  else body = Object.keys(S.drivers).length ? `<div class="tblw"><table><tr><th>Bought mainly on</th><th>Closed trades</th><th>Avg vs universe</th><th>Thesis right</th></tr>${Object.entries(S.drivers).sort((a, b) => b[1].avg_excess - a[1].avg_excess).map(([k, d]) => `<tr><td>${esc(S_LABEL()[k] || k)}</td><td>${d.trades}</td><td class="${cls(d.avg_excess)}">${pct(d.avg_excess)}</td><td>${pc0(d.right)}</td></tr>`).join("")}</table></div>` : empty("No closed trades yet.");
  return head("Brain / Reflections", "Looking back on our own decisions", "Sage writes a post-mortem on every closed position, a daily reflection (went well, went wrong, next) and a weekly one. With a Claude key the weekly reflection adds lessons and proposals.")
   + tabs("reflections", [["trades", "Post-mortems", R.filter(r => r.type === "trade").length], ["daily", "Daily", R.filter(r => r.type === "daily").length], ["weekly", "Weekly", R.filter(r => r.type === "weekly").length], ["drivers", "Buy reasons"]], v) + body;
},
knowledge() {
  const v = sub || "feed", K = S.knowledge, items = K.items;
  let body;
  if (v === "sources") body = K.sources.map(s => `<div class="kitem"><b>${esc(s.name)}</b> <span class="mini">${esc(s.kind || "")} · checked ${ago(s.last_check)}</span>${s.error ? ` <span class="mini neg">${esc(s.error)}</span>` : ""}<div class="mini">${esc(s.focus || "")}</div><div class="mini"><a href="${esc(s.url)}" target="_blank" rel="noopener noreferrer">${esc(s.url)}</a> · <a href="#" onclick="event.preventDefault();act('/api/knowledge/source/${s.id}/delete','Source removed')">remove</a></div></div>`).join("")
    + card("Follow a new source", `<form class="fbar" onsubmit="event.preventDefault();addSource()"><input id="ksName" placeholder="Name"><input id="ksUrl" placeholder="YouTube channel, @handle, blog or RSS link"><input id="ksFocus" placeholder="What they are good at"><button class="primary">Follow</button></form>`);
  else if (v === "lessons") { const L = items.filter(i => i.lessons?.length); body = L.length ? L.map(i => `<div class="kitem"><b>${esc(i.source_name)}: ${esc(i.title)}</b>${i.lessons.map(l => `<div class="ev"><span><span class="pill">${esc(l.touches)}</span> ${esc(l.lesson)}${l.change ? `<br><span class="mini gold">Proposed change: ${esc(l.change)}</span>` : ""}</span></div>`).join("")}</div>`).join("") : empty("No lessons yet. Press Learn on an item" + (S.ai ? "." : " (needs a Claude key in data/keys.env)."));
  }
  else body = `<div class="fbar"><button onclick="act('/api/knowledge/check','Checking sources')">↻ Check sources now</button><span class="mini">Read for free twice a day. Learn = Claude reads the item and writes lessons (a few cents); auto-learn is ${S.settings.knowledge_auto_learn ? "on, max " + S.settings.knowledge_weekly_cap + "/week" : "off"}.</span></div>`
    + (items.length ? items.map(i => `<div class="kitem"><div style="display:flex;gap:10px;align-items:flex-start"><div style="flex:1"><a href="${esc(i.link)}" target="_blank" rel="noopener noreferrer" style="color:var(--text)"><b>${esc(i.title)}</b></a><div class="mini">${esc(i.source_name)} · ${ago(i.t)} · ${i.status}</div>
      <div class="tags">${i.tags.map(t => `<span class="tag">${esc(S_LABEL()[t] || t)}</span>`).join("")}</div>${i.lessons?.length ? `<div class="mini pos">${i.lessons.length} lessons</div>` : ""}</div>
      ${i.status === "new" ? `<button class="primary" onclick="learn('${i.id}')" ${S.ai ? "" : "disabled title='Needs a Claude key'"}>Learn</button><button onclick="act('/api/knowledge/item/${i.id}/skip')">Skip</button>` : ""}</div></div>`).join("") : empty("No items yet: press Check sources now."));
  return head("Brain / Knowledge base", "What we learn from outside", "Investors and researchers the team follows. New videos and articles are read for free; Learn turns one into lessons, and a lesson that suggests a change becomes an improvement proposal for you.")
   + tabs("knowledge", [["feed", "New from sources", items.filter(i => i.status === "new").length], ["lessons", "Lessons", items.filter(i => i.lessons?.length).length], ["sources", "Sources", K.sources.length]], v) + body;
},
backtest() {
  const b = S.backtest;
  if (!b) return head("Brain / Backtest", "Does the method work on real prices?", "") + empty("No backtest in this workspace. Run <code>python -m stockai backtest --years 4</code> on the laptop; the result is in BACKTEST.md.");
  const r = (k, l) => `<tr><td><b>${l}</b></td><td class="${cls(b[k].total)}">${pct(b[k].total)}</td><td>${pct(b[k].per_year)}</td><td class="neg">${pct(b[k].max_drawdown)}</td><td>${pc0(b[k].volatility)}</td><td>${num(b[k].sharpe)}</td></tr>`;
  return head("Brain / Backtest", "Does the method work on real prices?", `Real daily prices ${esc(b.period)}, costs included, no news (old headlines are not freely available). The universe is today's list (hindsight).`)
   + `<div class="tblw"><table><tr><th></th><th>Total</th><th>Per year</th><th>Max drawdown</th><th>Volatility</th><th>Sharpe</th></tr>${r("learning", "Team, learning brain")}${r("fixed", "Team, frozen weights")}${r("benchmark", "Buy & hold universe")}</table></div>`
   + card("Per year", `<div class="tblw"><table><tr><th>Year</th><th>Learning</th><th>Frozen</th><th>Buy & hold</th></tr>${b.per_year.map(y => `<tr><td>${y.year}</td><td class="${cls(y.learning)}">${pct(y.learning)}</td><td class="${cls(y.fixed)}">${pct(y.fixed)}</td><td class="${cls(y.benchmark)}">${pct(y.benchmark)}</td></tr>`).join("")}</table></div>`);
},
agents() {
  const sel = sub;
  return head("Operate / Agents", "The team", "Eight agents, one brain. Each has a role file (SOUL) that says what it does and the rules it may never break.")
   + `<div class="g5" style="grid-template-columns:repeat(auto-fit,minmax(300px,1fr))">${S.agents.map(a => `<div class="agentcard" ${a.id === sel ? 'style="border-color:var(--ok)"' : ""}><span class="orb ${a.status}"></span><div><b>${esc(a.name)}</b> <span class="mini" style="font-family:var(--mono)">${a.id}</span><div class="mini">${esc(OFFICE_ROOMS.find(r => r.agents.includes(a.id))?.n || "")}</div><p style="margin:6px 0">${esc(a.line)}</p>
     <div class="mini">${a.status === "running" ? "● working: " : a.status === "blocked" ? "waits for you · last: " : "last: "}${esc(a.title || "nothing yet")} ${a.t ? "· " + ago(a.t) : ""}</div><a class="mini" href="#logic/souls">Role file →</a></div></div>`).join("")}</div>`;
},
work() {
  return head("Operate / Agent work", "Every run, step by step", "Each cycle and review is one run. Every step shows which agent did what, so you can follow the team's work like a log.")
   + (S.runs.length ? S.runs.slice(0, 40).map((r, i) => `<details class="runbox" ${i === 0 ? "open" : ""}><summary>${sp(r.status)}<b>${r.kind}</b><span class="mini">${r.day} · ${ago(r.t)} · ${r.reason || ""}</span><span class="mini" style="margin-left:auto">${r.steps.length} steps${r.ms ? " · " + (r.ms / 1000).toFixed(1) + "s" : ""}</span></summary>
     <div style="margin-top:10px">${r.steps.map(s => `<div class="step"><span class="who">${esc(AGENT_INFO[s.agent]?.[0] || s.agent)}</span><span>${esc(s.text)}</span><span style="margin-left:auto">${s.status === "done" ? "" : sp(s.status)}</span></div>`).join("")}</div>${r.summary ? `<p class="mini">${esc(r.summary)}</p>` : ""}</details>`).join("") : empty("No runs yet."));
},
activity() {
  const agents = [...new Set(S.journal.map(j => j.agent))], kinds = [...new Set(S.journal.map(j => j.kind))];
  return head("Operate / Activity", "The team log", "Everything every agent wrote down: hypotheses, decisions, trades, alerts, lessons, reflections and improvements.")
   + `<div class="fbar"><select id="fa" onchange="filterAct()"><option value="">All agents</option>${agents.map(a => `<option>${esc(a)}</option>`).join("")}</select><select id="fk" onchange="filterAct()"><option value="">All kinds</option>${kinds.map(k => `<option>${esc(k)}</option>`).join("")}</select><input id="fq" placeholder="Search" oninput="filterAct()"></div><div id="actList" class="cardx">${actRows(S.journal)}</div>`;
}};

const after = {brain() { const el = $("#brainCanvas"); if (el && typeof Brain3D !== "undefined") { if (!el._b) el._b = Brain3D.mount(el, {labels: true, hud: true, height: 420}); el._b.update(S.agents, S.inbox.length, S.agents.filter(a => a.status === "running").length); } }};

// ------------------------------------------------------------------------------------------------ pieces
const S_LABEL = () => ({momentum_3m: "3m momentum", momentum_1m: "1m momentum", trend: "Trend", low_volatility: "Low volatility", drawdown: "From peak", news_sentiment: "News tone", esg: "ESG", risk: "Risk", costs: "Costs"});
function thesisTxt(t) { return t ? `score ${num(t.score)} on ` + (t.drivers || []).map(d => `${S_LABEL()[d.signal] || d.signal} ${num(d.value)}`).join(", ") + ` (${t.day})` : "–"; }
function orderTable(list, buttons) {
  return `<div class="tblw"><table><tr><th>Order</th><th>Why</th><th>Risk manager</th><th>${buttons ? "" : "Status"}</th></tr>${list.map(o => `<tr><td><b class="${o.side === "buy" ? "pos" : "neg"}">${o.side.toUpperCase()}</b> ${o.ticker} · ${money(o.amount)}<div class="mini">${o.day}</div></td><td class="mini">${esc(o.why)}${o.thesis ? "<br>" + thesisTxt(o.thesis) : ""}</td><td class="mini">${esc((o.risk?.notes || []).join("; "))}</td>
   <td style="white-space:nowrap">${buttons ? `<button class="primary" onclick="act('/api/order/${o.id}/approve','Approved')">Approve</button> <button class="danger" onclick="act('/api/order/${o.id}/reject','Rejected')">Reject</button>` : sp(o.status)}</td></tr>`).join("")}</table></div>`;
}
function impCard(i) {
  const e = i.evidence || {};
  return `<div class="imp ${i.status}"><div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap"><h4>${esc(i.title)}</h4>${sp(i.status)}<span class="mini">${i.day} · by ${esc(AGENT_INFO[i.by]?.[0] || i.by)} · ${esc(i.kind)}</span></div>
   <div class="mini" style="margin-top:4px"><b>Why:</b> ${esc(i.hypothesis)}</div>
   ${e.holdout_n ? `<div class="mini"><b>Test:</b> IC ${num(e.holdout_ic_before, 3)} → ${num(e.holdout_ic_after, 3)} on the newest ${e.holdout_n} independent periods it was not learned from.</div>` : ""}
   ${e.source ? `<div class="mini"><b>Source:</b> <a href="${esc(e.source)}" target="_blank" rel="noopener noreferrer">${esc(e.source)}</a></div>` : ""}
   ${i.followup ? `<div class="mini"><b>Follow-up:</b> ${i.followup.held ? "held" : "did not hold"} over ${i.followup.n} new periods (IC ${num(i.followup.ic, 3)}).</div>` : ""}
   ${i.status === "proposed" ? `<div style="margin-top:8px;display:flex;gap:8px"><button class="primary" onclick="act('/api/improvement/${i.id}/approve','Approved: change it in config.py')">Approve</button><button onclick="act('/api/improvement/${i.id}/dismiss','Dismissed')">Dismiss</button></div>` : ""}</div>`;
}
function reflDaily(r) {
  const col = (t, a, c) => `<div><span class="lab ${c}">${t}</span>${(a || []).map(x => `<div class="mini" style="color:var(--text);margin:4px 0">• ${esc(x)}</div>`).join("") || '<div class="mini">–</div>'}</div>`;
  return `<div class="mini">Portfolio <b class="${cls(r.return)}">${pct(r.return, 2)}</b> vs universe ${pct(r.universe, 2)} · ${r.trades} trades · ${r.blocked} blocked</div><div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px;margin-top:10px">${col("Went well", r.went_well, "pos")}${col("Went wrong", r.went_wrong, "neg")}${col("Next", r.next, "gold")}</div>`;
}
function newsRows(L) { return L.length ? L.slice(0, 120).map(n => `<div class="ev"><span class="pill">${n.ticker}</span>${sig(n.sentiment)}${n.controversy > 0 ? ` <span class="pill nogo">ESG ${num(n.controversy)}</span>` : ""}<span>${n.link ? `<a href="${esc(n.link)}" target="_blank" rel="noopener noreferrer" style="color:var(--text)">${esc(n.title)}</a>` : esc(n.title)} <span class="mini">· ${ago(n.t)} · ${n.by}${n.why ? " · " + esc(n.why) : ""}</span></span></div>`).join("") : empty("No news yet."); }
function filterNews() { const q = ($("#nq").value || "").toLowerCase(); $("#newsList").innerHTML = newsRows(S.news.filter(n => !q || n.ticker.toLowerCase() === q || n.title.toLowerCase().includes(q))); }
function actRows(L) { return L.slice(0, 300).map(j => `<div class="ev"><time>${esc(j.day)}</time><span><span class="pill">${esc(j.kind)}</span> <b>${esc(AGENT_INFO[j.agent]?.[0] || j.agent)}</b> ${esc(j.text)}</span></div>`).join("") || `<div class="empty">Nothing yet.</div>`; }
function filterAct() { const a = $("#fa").value, k = $("#fk").value, q = ($("#fq").value || "").toLowerCase(); $("#actList").innerHTML = actRows(S.journal.filter(j => (!a || j.agent === a) && (!k || j.kind === k) && (!q || j.text.toLowerCase().includes(q)))); }
function addSource() { const url = $("#ksUrl").value.trim(); if (!url) return; act("/api/knowledge/source", "Following " + url, {name: $("#ksName").value.trim(), url, focus: $("#ksFocus").value.trim()}); }
async function learn(id) { toast("Claude is reading it…"); try { const r = await api(`/api/knowledge/item/${id}/learn`, {}); if (r.ok) toast(r.lessons.length + " lessons learned"); else toast(r.error, true); } catch (e) { } refresh(); }
