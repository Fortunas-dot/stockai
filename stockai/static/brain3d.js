// Ported from Fortuna HQ (E-com Agents).
/* Neural core: a rotating 3D point-cloud brain on a canvas. Same technique as the Fortuna app's
   LearnedSphere (Fibonacci points, perspective, front-facing labels, core glow, scan line, HUD),
   shaped as two hemispheres with folds, a cerebellum and a brainstem. Not decoration: every agent
   is a node in its live colour, signals travel from working agents to the core, and the share of
   lit points grows with how busy the team is. Click to spin it. Still when off-screen or when the
   viewer asks for reduced motion. */
const Brain3D = (() => {
  const COL = {running: "79,209,197", blocked: "242,193,78", idle: "120,132,152", core: "191,243,238"};
  let seed = 7;
  const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const PTS = [];
  const N = 1300;
  for (let i = 0; i < N; i++) {                           // two hemispheres from one Fibonacci sphere each
    const side = i % 2 ? 1 : -1, k = i >> 1, M = N / 2;
    const fy = 1 - (2 * (k + 0.5)) / M, r = Math.sqrt(1 - fy * fy), th = k * 2.399963;
    const fold = 1 + 0.06 * Math.sin(9 * th + 4 * fy) * Math.cos(7 * fy + 2 * th);
    let x = Math.cos(th) * r * 0.46 * fold, y = fy * 0.6 * fold, z = Math.sin(th) * r * 0.92 * fold;
    if (x * side < -0.05) x = -0.05 * side + (x + 0.05 * side) * 0.22;   // flat inner wall between the halves
    if (y < -0.32) y = -0.32 + (y + 0.32) * 0.45;                        // flatter base
    PTS.push({x: x + side * 0.31, y, z, rank: (i * 0.618034) % 1});
  }
  for (let i = 0; i < 170; i++) {                          // cerebellum, back and low
    const fy = 1 - (2 * (i + 0.5)) / 170, r = Math.sqrt(1 - fy * fy), th = i * 2.399963;
    PTS.push({x: Math.cos(th) * r * 0.36, y: -0.46 + fy * 0.15, z: -0.58 + Math.sin(th) * r * 0.24, rank: rnd()});
  }
  for (let i = 0; i < 60; i++) {                           // brainstem
    const t = i / 60, a = i * 2.4;
    PTS.push({x: Math.cos(a) * 0.07, y: -0.42 - t * 0.48, z: -0.3 + Math.sin(a) * 0.07, rank: rnd()});
  }
  const KNOT = [14, 1011, 288, 702, 527, 1213, 845, 150, 1100];   // fixed spots spread over the surface

  function mount(el, opt = {}) {
    const cv = document.createElement("canvas");
    cv.setAttribute("role", "img");
    cv.setAttribute("aria-label", "Neural core: the team's agents as nodes on a rotating brain, coloured by live status");
    cv.style.cssText = "display:block;width:100%;cursor:pointer";
    el.innerHTML = ""; el.appendChild(cv);
    const ctx = cv.getContext("2d");
    const st = {angle: 0.6, t: 0, boost: 0, agents: [], need: 0, signals: 0, visible: true, raf: 0, last: 0};
    const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
    let W = 0, H = 0, dpr = 1;
    const size = () => {
      dpr = Math.min(2, devicePixelRatio || 1);
      W = el.clientWidth || 400; H = opt.height || Math.round(W * 0.82);
      cv.width = W * dpr; cv.height = H * dpr; cv.style.height = H + "px";
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      draw();
    };
    const proj = (p, cx, cy, S) => {
      const c = Math.cos(st.angle), s = Math.sin(st.angle);
      const x1 = p.x * c + p.z * s, z1 = -p.x * s + p.z * c;
      const T = -0.22, c2 = Math.cos(T), s2 = Math.sin(T);
      const y1 = p.y * c2 - z1 * s2, z2 = p.y * s2 + z1 * c2;
      const k = 1 / (1 - z2 * 0.3);
      return {x: cx + x1 * S * k, y: cy - y1 * S * k, z: z2, k};
    };
    function draw() {
      if (!W) return;
      const cx = W / 2, cy = H / 2 + (opt.hud ? 6 : 0), S = Math.min(W, H) * 0.62;
      const t = st.t, busy = st.agents.filter(a => a.status === "running").length;
      const lit = Math.min(0.85, 0.28 + 0.09 * busy + 0.06 * st.need);
      ctx.clearRect(0, 0, W, H);
      let g = ctx.createRadialGradient(cx, cy, 0, cx, cy, S * 1.05);
      g.addColorStop(0, "rgba(142,124,255,.16)"); g.addColorStop(1, "rgba(142,124,255,0)");
      ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
      const br = 0.5 + 0.5 * Math.sin(t * 1.8);                       // breathing core
      g = ctx.createRadialGradient(cx, cy, 0, cx, cy, S * (0.42 + 0.05 * br));
      g.addColorStop(0, `rgba(${COL.core},${0.42 + 0.12 * br})`); g.addColorStop(0.5, "rgba(79,209,197,.12)"); g.addColorStop(1, "rgba(79,209,197,0)");
      ctx.fillStyle = g; ctx.beginPath(); ctx.arc(cx, cy, S * 0.6, 0, 7); ctx.fill();
      ctx.save(); ctx.translate(cx, cy); ctx.rotate(-0.38);              // tilted orbit and its satellite
      ctx.strokeStyle = "rgba(242,193,78,.22)"; ctx.lineWidth = 1; ctx.beginPath(); ctx.ellipse(0, 0, S * 0.98, S * 0.2, 0, 0, 7); ctx.stroke();
      ctx.setLineDash([2, 6]); ctx.strokeStyle = "rgba(142,124,255,.22)"; ctx.beginPath(); ctx.ellipse(0, 0, S * 0.86, S * 0.34, 0.9, 0, 7); ctx.stroke(); ctx.setLineDash([]);
      const sa = t * 0.7, sx = S * 0.98 * Math.cos(sa), sy = S * 0.2 * Math.sin(sa);
      ctx.fillStyle = `rgba(242,193,78,${Math.sin(sa) > 0 ? 1 : 0.3})`; ctx.beginPath(); ctx.arc(sx, sy, 3.5, 0, 7); ctx.fill();
      ctx.restore();
      const P = PTS.map(p => Object.assign(proj(p, cx, cy, S), {rank: p.rank}));
      const knots = st.agents.slice(0, KNOT.length).map((a, i) => Object.assign({}, P[KNOT[i]], {a, i}));
      ctx.lineWidth = 0.8;                                             // spokes to the core and links between nodes
      knots.forEach((q, i) => {
        const c = COL[q.a.status] || COL.idle, o = q.z > -0.2 ? 0.28 : 0.1;
        ctx.strokeStyle = `rgba(${c},${o})`; ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(q.x, q.y); ctx.stroke();
        const n = knots[(i + 2) % knots.length];
        ctx.strokeStyle = `rgba(79,209,197,${q.z > -0.2 || n.z > -0.2 ? 0.16 : 0.05})`; ctx.beginPath(); ctx.moveTo(q.x, q.y); ctx.lineTo(n.x, n.y); ctx.stroke();
      });
      for (const pass of [0, 1]) {                                      // points: back half first, then front
        for (const q of P) {
          if ((q.z >= 0) !== !!pass) continue;
          const d = (q.z + 1) / 2, on = q.rank < lit;
          const r = (on ? 1.35 : 0.95) * q.k * (0.55 + 0.45 * d);
          ctx.fillStyle = on ? `rgba(79,209,197,${0.18 + 0.77 * d * d})` : `rgba(150,165,190,${0.08 + 0.3 * d})`;
          ctx.fillRect(q.x - r, q.y - r, r * 2, r * 2);
        }
      }
      ctx.save(); ctx.beginPath(); ctx.ellipse(cx, cy, S * 0.8, S * 0.62, 0, 0, 7); ctx.clip();   // scan line
      const sy2 = cy + Math.sin(t * 0.9) * S * 0.6;
      g = ctx.createLinearGradient(0, sy2 - 16, 0, sy2 + 16);
      g.addColorStop(0, "rgba(79,209,197,0)"); g.addColorStop(0.5, "rgba(79,209,197,.13)"); g.addColorStop(1, "rgba(79,209,197,0)");
      ctx.fillStyle = g; ctx.fillRect(0, sy2 - 16, W, 32); ctx.restore();
      knots.forEach((q, i) => {                                         // signals travelling to the core
        if (q.a.status !== "running") return;
        for (let j = 0; j < 2; j++) {
          const f = (t * 0.55 + i * 0.17 + j * 0.5) % 1;
          ctx.fillStyle = `rgba(${COL.running},${0.9 * (1 - f)})`;
          ctx.beginPath(); ctx.arc(q.x + (cx - q.x) * f, q.y + (cy - q.y) * f, 2.2, 0, 7); ctx.fill();
        }
      });
      knots.sort((a, b) => a.z - b.z).forEach(q => {                    // nodes and front-facing labels
        const c = COL[q.a.status] || COL.idle, d = (q.z + 1) / 2;
        const r = (q.a.status === "blocked" ? 6 : 4.5) * q.k * (1 + (q.a.status !== "idle" ? 0.22 * Math.sin(t * 3 + q.i) : 0));
        ctx.fillStyle = `rgba(${c},${0.12 + 0.12 * d})`; ctx.beginPath(); ctx.arc(q.x, q.y, r * 2.6, 0, 7); ctx.fill();
        ctx.fillStyle = `rgba(${c},${0.35 + 0.65 * d})`; ctx.strokeStyle = "rgba(7,9,13,.7)"; ctx.lineWidth = 1.2;
        ctx.beginPath(); ctx.arc(q.x, q.y, r, 0, 7); ctx.fill(); ctx.stroke();
        const lo = Math.max(0, Math.min(1, (q.z + 0.05) * 3));
        if (opt.labels && lo > 0) {
          const name = (q.a.name || q.a.id).toUpperCase() + (q.a.status === "blocked" ? " · NEEDS YOU" : "");
          ctx.font = "500 11px 'JetBrains Mono', monospace"; ctx.fillStyle = `rgba(${q.a.status === "idle" ? "201,208,220" : c},${lo})`;
          ctx.fillText(name, q.x + 10, q.y - 8);
        }
      });
      if (opt.hud) {                                                    // HUD: corners + live readouts
        const m = 10, L = 16;
        ctx.strokeStyle = "rgba(242,193,78,.55)"; ctx.lineWidth = 1.5;
        [[m, m, 1, 1], [W - m, m, -1, 1], [m, H - m, 1, -1], [W - m, H - m, -1, -1]].forEach(([x, y, sx3, sy3]) => {
          ctx.beginPath(); ctx.moveTo(x, y + L * sy3); ctx.lineTo(x, y); ctx.lineTo(x + L * sx3, y); ctx.stroke();
        });
        ctx.font = "500 10.5px 'JetBrains Mono', monospace";
        ctx.fillStyle = `rgba(79,209,197,${0.45 + 0.55 * br})`; ctx.beginPath(); ctx.arc(m + 18, m + 18, 3, 0, 7); ctx.fill();
        ctx.fillStyle = "#4FD1C5"; ctx.fillText(busy ? `THINKING LIVE · ${busy} WORKING` : "CORE ONLINE", m + 28, m + 22);
        ctx.fillStyle = "#8B95A7"; ctx.textAlign = "right"; ctx.fillText(`${st.signals} SIGNALS`, W - m - 10, m + 22);
        ctx.fillText(`${st.need} NEED YOU`, W - m - 10, H - m - 10); ctx.textAlign = "left";
        ctx.fillText(`${st.agents.length} AGENTS`, m + 10, H - m - 10);
      }
    }
    function loop(ts) {
      st.raf = 0;
      if (!st.visible || document.hidden) return;
      const dt = Math.min(0.05, ((ts - (st.last || ts)) / 1000) || 0.016); st.last = ts;
      st.t += dt; st.angle += dt * (0.28 + st.boost); st.boost *= Math.pow(0.35, dt);
      draw(); st.raf = requestAnimationFrame(loop);
    }
    const play = () => { if (!reduced && !st.raf && st.visible && !document.hidden) { st.last = 0; st.raf = requestAnimationFrame(loop); } };
    new IntersectionObserver(e => { st.visible = e[0].isIntersecting; play(); }).observe(cv);
    document.addEventListener("visibilitychange", play);
    cv.addEventListener("click", () => { st.boost = 4.5; play(); });
    new ResizeObserver(size).observe(el);
    size(); play();
    return {update(agents, need, signals) { st.agents = agents || []; st.need = need || 0; st.signals = signals || 0; if (reduced || !st.raf) draw(); }};
  }
  return {mount, PTS};
})();
