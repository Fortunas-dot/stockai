// Ported from Fortuna HQ (E-com Agents): the office canvas. Needs OFFICE_ROOMS, AGENT_INFO, S, page, esc, refresh.
const Office3D = (() => {
  const C = {cyan: "79,209,197", gold: "242,193,78", violet: "142,124,255", grey: "120,132,152", ice: "191,243,238"};
  const RING = 1.32, HEX = 0.38, TH = 0.07, TAU = Math.PI * 2, DEPTH = 5.5;
  const HOME = {yaw: 0.42, pitch: 0.64, zoom: 1, tx: 0, tz: 0};
  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
  const ease = f => 1 - Math.pow(1 - f, 3);
  const ang = i => Math.PI / 2 + i * Math.PI / 3;
  const CEN = OFFICE_ROOMS.map((_, i) => ({x: Math.cos(ang(i)) * RING, z: Math.sin(ang(i)) * RING}));
  const rotY = (p, a) => { const c = Math.cos(a), s = Math.sin(a); return [p[0] * c - p[2] * s, p[1], p[0] * s + p[2] * c]; };

  // hologram geometry, local to the platform top
  const seg = (a, b, n) => Array.from({length: n}, (_, i) => a.map((v, j) => v + (b[j] - v) * i / n));
  const rect = (w, h, n) => { const c = [[-w / 2, 0, 0], [w / 2, 0, 0], [w / 2, h, 0], [-w / 2, h, 0]]; return c.flatMap((p, i) => seg(p, c[(i + 1) % 4], n)); };
  const GLOBE = Array.from({length: 90}, (_, i) => { const y = 1 - 2 * (i + 0.5) / 90, s = Math.sqrt(1 - y * y), th = i * 2.399963; return [Math.cos(th) * s * 0.15, y * 0.15, Math.sin(th) * s * 0.15]; });
  const OV = [[0, 0.2, 0], [0, -0.13, 0], [0.11, 0, 0], [-0.11, 0, 0], [0, 0, 0.11], [0, 0, -0.11]];
  const DIAMOND = [[0, 2], [0, 3], [0, 4], [0, 5], [1, 2], [1, 3], [1, 4], [1, 5], [2, 4], [4, 3], [3, 5], [5, 2]].flatMap(([a, b]) => seg(OV[a], OV[b], 7));
  const FRAME_H = [0.13, 0.1625, 0.178];   // 1:1, 4:5, 9:16
  const FRAMES = [[0.13, -0.09], [0.13, 0], [0.1, 0.09]].map(([w, z], j) => rect(w, FRAME_H[j], 8).map(p => [p[0], p[1], z]));
  const TILE = rect(0.09, 0.09, 5);
  const HOLO = {
    rings(t){ const o = []; [[0.1, 0.19, 1], [0.2, 0.15, -1], [0.3, 0.1, 1]].forEach(([y, r, d], j) => { for (let i = 0; i < 32; i++) { const a = i / 32 * TAU + t * 0.6 * d; o.push([Math.cos(a) * r, y + 0.012 * Math.sin(t * 1.4 + j), Math.sin(a) * r, 0.4 + 0.6 * Math.max(0, Math.sin(a * 2 - t * 2.2 + j))]); } });
      for (let i = 0; i < 9; i++) o.push([0, 0.04 + i * 0.035, 0, 0.5 + 0.5 * Math.sin(t * 4 - i)]); return o; },
    globe(t){ const sw = t * 1.7, o = GLOBE.map(p => { const q = rotY(p, t * 0.35), d = (((sw - Math.atan2(q[2], q[0])) % TAU) + TAU) % TAU; return [q[0], q[1] + 0.24, q[2], Math.max(0.2, 1 - d / 1.8)]; });
      for (let i = 1; i <= 8; i++) o.push([Math.cos(sw) * 0.15 * i / 8, 0.24, Math.sin(sw) * 0.15 * i / 8, 1]); return o; },
    diamond(t){ return DIAMOND.map(p => { const q = rotY(p, t * 0.8); return [q[0], q[1] + 0.22 + 0.02 * Math.sin(t * 1.6), q[2], 0.55 + 0.45 * Math.sin(p[1] * 20 + t * 3)]; }); },
    tiles(t){ const o = [], hot = Math.floor(t * 0.8) % 4; for (let j = 0; j < 4; j++) { const a = j * TAU / 4 + t * 0.25, y = 0.08 + j * 0.05 + 0.015 * Math.sin(t * 1.8 + j);
      TILE.forEach(p => { const q = rotY(p, a - Math.PI / 2); o.push([q[0] + Math.cos(a) * 0.13, q[1] + y, q[2] + Math.sin(a) * 0.13, j === hot ? 1 : 0.45]); }); } return o; },
    frames(t){ const r = 0.5 * Math.sin(t * 0.4), scan = (t * 0.5) % 1; return FRAMES.flatMap((F, j) => F.map(p => { const q = rotY(p, r); return [q[0], q[1] + 0.08, q[2], Math.abs(p[1] / FRAME_H[j] - scan) < 0.12 ? 1 : 0.45]; })); },
    wave(t){ const o = []; for (let i = 0; i < 10; i++) for (let j = 0; j < 10; j++) { const x = (i / 9 - 0.5) * 0.42, z = (j / 9 - 0.5) * 0.42, h = Math.sin(x * 15 + t * 2) * Math.cos(z * 12 + t * 1.4); o.push([x, 0.15 + 0.04 * h, z, 0.35 + 0.65 * (h + 1) / 2]); } return o; }
  };
  const BRAIN = Brain3D.PTS.filter((_, i) => i % 2 === 0);

  // circuit traces on the floor: room → next room (pipeline order) and room → brain
  const lerp = (a, b, f) => ({x: a.x + (b.x - a.x) * f, z: a.z + (b.z - a.z) * f});
  const unit = (v, L = 1) => { const n = Math.hypot(v.x, v.z) || 1; return {x: v.x / n * L, z: v.z / n * L}; };
  const add = (a, b) => ({x: a.x + b.x, z: a.z + b.z});
  const turn = (v, a) => ({x: v.x * Math.cos(a) - v.z * Math.sin(a), z: v.x * Math.sin(a) + v.z * Math.cos(a)});
  const O = {x: 0, z: 0};
  const RINGT = CEN.map((c, i) => { const n = CEN[(i + 1) % 6], d = unit({x: n.x - c.x, z: n.z - c.z}, HEX * 0.8), A = add(c, d), B = add(n, {x: -d.x, z: -d.z});
    return [A, add(A, unit(A, -0.12)), add(B, unit(B, -0.12)), B]; });
  const BRAINT = CEN.map(c => [lerp(O, c, 1 - HEX * 0.8 / RING), lerp(O, c, 0.62), turn(lerp(O, c, 0.54), 0.14), turn(unit(c, 0.36), 0.14)]);
  const LEN = pts => pts.slice(1).map((p, i) => Math.hypot(p.x - pts[i].x, p.z - pts[i].z));
  const RINGL = RINGT.map(LEN), BRAINL = BRAINT.map(LEN);
  function along(pts, ls, f){ let L = ls.reduce((s, l) => s + l, 0) * f; for (let i = 0; i < ls.length; i++) { if (L <= ls[i]) return lerp(pts[i], pts[i + 1], ls[i] ? L / ls[i] : 0); L -= ls[i]; } return pts[pts.length - 1]; }

  function mount(host){
    const keep = k => { try { return localStorage.getItem("office." + k) !== "off"; } catch { return true; } };
    const save = (k, on) => { try { localStorage.setItem("office." + k, on ? "on" : "off"); } catch {} };
    host.innerHTML = `<div class="ostage">
      <div class="otop"><div class="otitle"><span class="lab">Fortuna Capital / Office</span><h1>The trading floor</h1><p>Six desks around one brain. Pulses run where agents are working; gold means it waits on you.</p></div>
        <div class="oright"><span class="pgmeta"><span class="loaded"></span><button type="button" onclick="refresh()">↻ Refresh</button></span><div class="ostat" id="oStat"></div><a class="oenter" href="#work">Agent work →</a></div></div>
      <div class="ocards">${OFFICE_ROOMS.map((r, i) => `<a class="ocard" href="${r.link}" data-room="${i}"></a>`).join("")}</div>
      <div class="oagent" hidden></div>
      <div class="ofloor"></div>
      <div class="obar"><div class="otabs" role="group" aria-label="Departments">${OFFICE_ROOMS.map((r, i) => `<button type="button" data-act="room" data-i="${i}"><kbd>${i + 1}</kbd>${esc(r.n)}</button>`).join("")}</div>
        <div class="otools"><button type="button" data-act="links" aria-pressed="${keep("links")}">Links</button><button type="button" data-act="reset">Reset view</button><button type="button" data-act="zout" aria-label="Zoom out">−</button><button type="button" data-act="zin" aria-label="Zoom in">+</button><button type="button" data-act="life" aria-pressed="${keep("life")}">Office life</button></div>
        <span class="ohint">Drag to explore · Scroll to zoom · Select an agent</span></div>
    </div><div class="olist"></div>`;
    const stage = host.querySelector(".ostage"), cv = document.createElement("canvas"), ctx = cv.getContext("2d");
    cv.setAttribute("role", "img");
    cv.setAttribute("aria-label", "The trading floor: six desks around the portfolio brain, agents shown as glowing orbs in their live status");
    stage.prepend(cv);
    const cards = [...host.querySelectorAll(".ocard")], tabs = [...host.querySelectorAll("[data-act=room]")], panel = host.querySelector(".oagent");
    const st = {...HOME, goal: null, focus: -1, t: 0, at: 0, boot: reduced ? 99 : 0, life: keep("life"), links: keep("links"), raf: 0, last: 0, lastDraw: 0, idle: 0, drag: null, hover: -1, sel: null, orbs: [], tops: []};
    if (!reduced) Object.assign(st, {yaw: HOME.yaw - 1.4, zoom: 0.6, pitch: 0.95, goal: {...HOME, speed: 1.4}});
    let rooms = [], W = 0, H = 0, F = 1, cx = 0, cy = 0;

    const P = (x, y, z) => {
      const dx = x - st.tx, dz = z - st.tz, c = Math.cos(st.yaw), s = Math.sin(st.yaw);
      const x1 = dx * c - dz * s, z1 = dx * s + dz * c, cp = Math.cos(st.pitch), sp = Math.sin(st.pitch);
      const y2 = y * cp - z1 * sp, z2 = y * sp + z1 * cp, k = st.zoom * F / (1 - z2 / DEPTH);
      return {x: cx + x1 * k, y: cy - y2 * k, z: z2, k};
    };
    const poly = pts => { ctx.beginPath(); pts.forEach((q, i) => i ? ctx.lineTo(q.x, q.y) : ctx.moveTo(q.x, q.y)); ctx.closePath(); };
    const circle = (r, y, x0 = 0, z0 = 0, n = 64) => { ctx.beginPath(); for (let i = 0; i <= n; i++) { const a = i / n * TAU, q = P(x0 + Math.cos(a) * r, y, z0 + Math.sin(a) * r); i ? ctx.lineTo(q.x, q.y) : ctx.moveTo(q.x, q.y); } };
    const trace = pts => { ctx.beginPath(); pts.forEach((p, i) => { const q = P(p.x, 0, p.z); i ? ctx.lineTo(q.x, q.y) : ctx.moveTo(q.x, q.y); }); };
    const glow = (x, y, r, col, a) => { const g = ctx.createRadialGradient(x, y, 0, x, y, r); g.addColorStop(0, `rgba(${col},${a})`); g.addColorStop(1, `rgba(${col},0)`); ctx.fillStyle = g; ctx.fillRect(x - r, y - r, r * 2, r * 2); };
    const rise = i => ease(clamp((st.boot - 0.3 - i * 0.14) / 0.75));

    function size(){
      const dpr = Math.min(1.5, devicePixelRatio || 1);
      W = stage.clientWidth; H = stage.clientHeight;
      if (!W || !H) return;
      cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      F = Math.min(W * 0.25, H * 0.33); cx = W / 2; cy = H * 0.53;
      draw();
    }

    function pulses(pts, ls, phase, n){
      for (let j = 0; j < n; j++) {
        const f = (phase + j / n) % 1;
        for (let m = 4; m >= 0; m--) {
          const ff = f - m * 0.02; if (ff < 0) continue;
          const p = along(pts, ls, ff), q = P(p.x, 0.004, p.z), s = q.k / F;
          ctx.globalAlpha = (1 - m / 5) * 0.95;
          ctx.fillStyle = m ? `rgb(${C.cyan})` : `rgb(${C.ice})`;
          ctx.beginPath(); ctx.arc(q.x, q.y, (2.6 - m * 0.4) * s, 0, TAU); ctx.fill();
          if (!m) { ctx.globalAlpha = 1; glow(q.x, q.y, 11 * s, C.cyan, 0.35); }
        }
      }
      ctx.globalAlpha = 1;
    }

    function drawRoom(i){
      const r = rooms[i] || {list: [], need: 0, live: false}, c = CEN[i], e = rise(i), y0 = -0.5 * (1 - e), al = e, t = st.at + i * 1.7;
      if (al <= 0.01) return;
      const a0 = ang(i) + Math.PI / 6, col = r.live ? C.cyan : C.violet, hov = st.hover === i || st.focus === i;
      const V = (y, f = 1) => Array.from({length: 6}, (_, j) => { const a = a0 + j * Math.PI / 3; return P(c.x + Math.cos(a) * HEX * f, y, c.z + Math.sin(a) * HEX * f); });
      const bot = V(y0), top = V(y0 + TH), base = y0 + TH, cc = P(c.x, y0, c.z);
      ctx.globalCompositeOperation = "lighter";
      glow(cc.x, cc.y, HEX * cc.k * 1.5, col, (r.live ? 0.16 : 0.08) * al);
      ctx.globalCompositeOperation = "source-over";
      [0, 1, 2, 3, 4, 5].map(j => ({j, z: bot[j].z + bot[(j + 1) % 6].z})).sort((a, b) => a.z - b.z).forEach(({j}) => {
        const k = (j + 1) % 6; poly([bot[j], bot[k], top[k], top[j]]);
        ctx.fillStyle = `rgba(16,20,32,${0.95 * al})`; ctx.fill(); ctx.strokeStyle = `rgba(${C.violet},${0.32 * al})`; ctx.lineWidth = 1; ctx.stroke();
      });
      poly(top); ctx.fillStyle = `rgba(12,16,26,${0.92 * al})`; ctx.fill();
      const tc = P(c.x, base, c.z), g = ctx.createRadialGradient(tc.x, tc.y, 0, tc.x, tc.y, HEX * tc.k);
      g.addColorStop(0, `rgba(${col},${0.16 * al})`); g.addColorStop(1, `rgba(${col},0)`); ctx.fillStyle = g; ctx.fill();
      ctx.lineWidth = hov ? 2 : 1.3; ctx.strokeStyle = `rgba(${col},${(hov ? 1 : r.live ? 0.85 : 0.55) * al})`; ctx.stroke();
      ctx.setLineDash([3, 5]); poly(V(base + 0.001, 0.78)); ctx.lineWidth = 1; ctx.strokeStyle = `rgba(${C.violet},${0.3 * al})`; ctx.stroke(); ctx.setLineDash([]);
      if (r.need) { poly(V(base + 0.001, 0.9)); ctx.lineWidth = 1.4; ctx.strokeStyle = `rgba(${C.gold},${(0.5 + 0.35 * Math.sin(st.at * 3)) * al})`; ctx.stroke(); }
      st.tops.push({i, pts: top});
      // light cone from the projector to the hologram, then the hologram points
      ctx.globalCompositeOperation = "lighter";
      const hp = P(c.x, base + 0.44, c.z), wb = 0.15 * tc.k, wt = 0.26 * hp.k, lg = ctx.createLinearGradient(tc.x, tc.y, hp.x, hp.y);
      lg.addColorStop(0, `rgba(${col},${0.13 * al})`); lg.addColorStop(1, `rgba(${col},0)`);
      ctx.fillStyle = lg; ctx.beginPath(); ctx.moveTo(tc.x - wb, tc.y); ctx.lineTo(tc.x + wb, tc.y); ctx.lineTo(hp.x + wt, hp.y); ctx.lineTo(hp.x - wt, hp.y); ctx.closePath(); ctx.fill();
      ctx.fillStyle = `rgb(${col})`;
      for (const p of HOLO[OFFICE_ROOMS[i].holo](t)) {
        const q = P(c.x + p[0], base + p[1], c.z + p[2]), sz = Math.max(0.6, 0.0048 * q.k);
        ctx.globalAlpha = (0.2 + 0.72 * p[3]) * al; ctx.fillRect(q.x - sz, q.y - sz, sz * 2, sz * 2);
      }
      ctx.globalAlpha = 1;
      // agents: glowing orbs around the hologram
      const n = r.list.length;
      r.list.forEach((a, j) => {
        const oa = ang(i) + (j - (n - 1) / 2) * 0.7, ox = c.x + Math.cos(oa) * 0.27, oz = c.z + Math.sin(oa) * 0.27, oy = base + 0.04 + 0.01 * Math.sin(st.at * 2 + j);
        const q = P(ox, oy, oz), s = q.k / F, oc = a.status === "running" ? C.cyan : a.status === "blocked" ? C.gold : C.grey;
        if (a.status === "running") {
          const b = P(ox, oy + 0.6, oz), bg = ctx.createLinearGradient(q.x, q.y, b.x, b.y);
          bg.addColorStop(0, `rgba(${C.cyan},${0.6 * al})`); bg.addColorStop(1, `rgba(${C.cyan},0)`);
          ctx.strokeStyle = bg; ctx.lineWidth = 2.4 * s; ctx.beginPath(); ctx.moveTo(q.x, q.y); ctx.lineTo(b.x, b.y); ctx.stroke();
        }
        const pu = a.status === "idle" ? 0 : 0.25 * Math.sin(st.at * 3 + j);
        glow(q.x, q.y, (13 + 4 * pu) * s, oc, (a.status === "idle" ? 0.16 : 0.5) * al);
        ctx.globalAlpha = (a.status === "idle" ? 0.7 : 1) * al; ctx.fillStyle = `rgb(${oc})`;
        ctx.beginPath(); ctx.arc(q.x, q.y, 3.6 * s, 0, TAU); ctx.fill();
        if (a.status !== "idle") { ctx.fillStyle = "#fff"; ctx.beginPath(); ctx.arc(q.x, q.y, 1.4 * s, 0, TAU); ctx.fill(); }
        ctx.globalAlpha = 1;
        if (st.sel === a.id) { ctx.strokeStyle = "rgba(245,251,255,.9)"; ctx.lineWidth = 1.2; ctx.beginPath(); ctx.arc(q.x, q.y, 8 * s, 0, TAU); ctx.stroke(); }
        if (st.zoom > 1.45 || st.sel === a.id || st.hoverOrb === a.id) {
          ctx.globalCompositeOperation = "source-over"; ctx.font = "500 10.5px 'JetBrains Mono', monospace";
          ctx.fillStyle = a.status === "idle" ? "rgba(201,208,220,.85)" : `rgb(${oc})`;
          ctx.fillText((AGENT_INFO[a.id]?.[0] || a.id).toUpperCase(), q.x + 9 * s, q.y - 7 * s);
          ctx.globalCompositeOperation = "lighter";
        }
        st.orbs.push({x: q.x, y: q.y, r: Math.max(11, 9 * s), a, i, z: q.z});
      });
      ctx.globalCompositeOperation = "source-over";
    }

    function drawBrain(){
      const e = ease(clamp((st.boot - 0.9) / 1.1));
      if (e <= 0.01) return;
      const t = st.at, yb = 0.8 + 0.03 * Math.sin(t * 1.2) - 0.35 * (1 - e);
      ctx.lineWidth = 1.2;
      [[0, 0.36], [0.09, 0.28], [0.18, 0.2]].forEach(([y, r], j) => {   // pedestal: stacked discs
        const yy = y - 0.3 * (1 - e);
        circle(r, yy, 0, 0, 48); ctx.fillStyle = `rgba(14,18,28,${0.9 * e})`; ctx.fill();
        ctx.strokeStyle = `rgba(${C.violet},${(0.45 + j * 0.12) * e})`; ctx.stroke();
      });
      const b0 = P(0, 0.18, 0), b1 = P(0, yb, 0), s = b1.k / F;
      ctx.globalCompositeOperation = "lighter";
      let g = ctx.createLinearGradient(b0.x, b0.y, b1.x, b1.y);
      g.addColorStop(0, `rgba(${C.cyan},${0.22 * e})`); g.addColorStop(1, `rgba(${C.cyan},0)`);
      ctx.strokeStyle = g; ctx.lineWidth = 14 * s; ctx.beginPath(); ctx.moveTo(b0.x, b0.y); ctx.lineTo(b1.x, b1.y); ctx.stroke();
      const br = 0.5 + 0.5 * Math.sin(t * 1.8);
      glow(b1.x, b1.y, 0.75 * b1.k, C.violet, 0.16 * e);
      glow(b1.x, b1.y, (0.4 + 0.04 * br) * b1.k, C.ice, (0.26 + 0.1 * br) * e);
      const busy = (S?.agents || []).filter(a => a.status === "running").length, need = rooms[0]?.need || 0;
      const lit = Math.min(0.85, 0.3 + 0.09 * busy + 0.05 * need), ca = Math.cos(t * 0.3), sa = Math.sin(t * 0.3), K = 0.42;
      for (const pass of [0, 1]) {
        ctx.fillStyle = pass ? `rgb(${C.cyan})` : "rgb(150,165,190)";
        for (const p of BRAIN) {
          if ((p.rank < lit) !== !!pass) continue;
          const q = P((p.x * ca - p.z * sa) * K, p.y * K + yb, (p.x * sa + p.z * ca) * K), d = clamp((q.z - b1.z) / 0.7 + 0.5), sz = (pass ? 1.25 : 0.9) * Math.max(0.6, 0.0042 * q.k);
          ctx.globalAlpha = (pass ? 0.18 + 0.77 * d : 0.06 + 0.26 * d) * e;
          ctx.fillRect(q.x - sz, q.y - sz, sz * 2, sz * 2);
        }
      }
      ctx.globalAlpha = 1;
      ctx.setLineDash([2, 6]); circle(0.52, yb - 0.04, 0, 0, 72); ctx.strokeStyle = `rgba(${C.violet},${0.35 * e})`; ctx.lineWidth = 1; ctx.stroke(); ctx.setLineDash([]);
      const so = t * 0.6, sat = P(Math.cos(so) * 0.52, yb - 0.04, Math.sin(so) * 0.52);
      glow(sat.x, sat.y, 9 * s, C.cyan, 0.6 * e); ctx.fillStyle = `rgba(${C.ice},${e})`; ctx.beginPath(); ctx.arc(sat.x, sat.y, 2.2 * s, 0, TAU); ctx.fill();
      ctx.globalCompositeOperation = "source-over";
    }

    function draw(){
      if (!W) return;
      const t = st.at, fade = clamp(st.boot / 1.2);
      ctx.globalCompositeOperation = "source-over"; ctx.globalAlpha = 1; ctx.clearRect(0, 0, W, H);
      let g = ctx.createRadialGradient(cx, cy, 0, cx, cy, Math.max(W, H) * 0.65);
      g.addColorStop(0, "rgba(142,124,255,.12)"); g.addColorStop(0.5, "rgba(79,209,197,.025)"); g.addColorStop(1, "rgba(7,9,13,0)");
      ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
      ctx.lineWidth = 1;                                                          // floor: polar grid
      for (let r = 0.62, j = 0; r <= 3; r += 0.44, j++) { circle(r, 0, 0, 0, 72); ctx.strokeStyle = `rgba(${C.violet},${(0.11 - j * 0.014) * fade})`; ctx.stroke(); }
      ctx.beginPath();
      for (let i = 0; i < 24; i++) { const a = i / 24 * TAU, p = P(Math.cos(a) * 0.42, 0, Math.sin(a) * 0.42), q = P(Math.cos(a) * 2.9, 0, Math.sin(a) * 2.9); ctx.moveTo(p.x, p.y); ctx.lineTo(q.x, q.y); }
      ctx.strokeStyle = `rgba(${C.violet},${0.05 * fade})`; ctx.stroke();
      if (!reduced && st.life) {                                                  // radial pulse from the brain
        const f = (t % 5) / 5; circle(0.36 + f * 2.5, 0.002, 0, 0, 72); ctx.lineWidth = 1.5; ctx.strokeStyle = `rgba(${C.cyan},${0.3 * (1 - f) * fade})`; ctx.stroke();
      }
      if (st.links) {                                                             // circuit traces
        ctx.lineWidth = 1.3;
        RINGT.forEach((pts, i) => { const live = i < 5 && rooms[i + 1]?.live; trace(pts); ctx.strokeStyle = live ? `rgba(${C.cyan},${0.5 * fade})` : `rgba(${C.violet},${(i < 5 ? 0.3 : 0.14) * fade})`; ctx.stroke(); });
        BRAINT.forEach((pts, i) => { const live = rooms[i]?.live; trace(pts); ctx.strokeStyle = live ? `rgba(${C.cyan},${0.5 * fade})` : `rgba(${C.violet},${0.26 * fade})`; ctx.stroke();
          const v = P(pts[1].x, 0, pts[1].z), w = P(pts[2].x, 0, pts[2].z); ctx.fillStyle = `rgba(${live ? C.cyan : C.violet},${0.7 * fade})`; ctx.fillRect(v.x - 1.5, v.y - 1.5, 3, 3); ctx.fillRect(w.x - 1.5, w.y - 1.5, 3, 3); });
        if (fade >= 1) {
          ctx.globalCompositeOperation = "lighter";
          RINGT.forEach((pts, i) => { if (i < 5 && rooms[i + 1]?.live) pulses(pts, RINGL[i], t * 0.3 + i * 0.13, 2); });
          BRAINT.forEach((pts, i) => { if (rooms[i]?.live) pulses(pts, BRAINL[i], t * 0.42 + i * 0.21, 3); });
          ctx.globalCompositeOperation = "source-over";
        }
      }
      st.orbs = []; st.tops = [];
      const objs = CEN.map((c, i) => ({i, z: P(c.x, 0, c.z).z})); objs.push({i: -1, z: P(0, 0, 0).z});
      objs.sort((a, b) => a.z - b.z).forEach(o => o.i < 0 ? drawBrain() : drawRoom(o.i));
      ctx.strokeStyle = "rgba(142,124,255,.45)"; ctx.lineWidth = 1.5;          // HUD corners
      [[12, 12, 1, 1], [W - 12, 12, -1, 1], [12, H - 12, 1, -1], [W - 12, H - 12, -1, -1]].forEach(([x, y, a, b]) => { ctx.beginPath(); ctx.moveTo(x, y + 18 * b); ctx.lineTo(x, y); ctx.lineTo(x + 18 * a, y); ctx.stroke(); });
      place();
    }

    // HTML cards and the agent panel follow the projected positions
    function place(){
      cards.forEach((el, i) => {
        const e = rise(i), c = CEN[i], q = P(c.x, -0.5 * (1 - e) + TH + 0.42, c.z), s = clamp(0.25 + 0.75 * q.k / (F * st.zoom), 0.72, 1.05);
        const w = (el._w || (el._w = el.offsetWidth)) * s, x = clamp(q.x, w / 2 + 8, W - w / 2 - 8);   // keep the card on screen, the stem still points at the room
        el.style.setProperty("--stem", clamp(50 + (q.x - x) / w * 100, 8, 92).toFixed(1) + "%");
        el.style.transform = `translate3d(${x.toFixed(1)}px,${q.y.toFixed(1)}px,0) translate(-50%,calc(-100% - 14px)) scale(${s.toFixed(3)})`;
        const off = (st.focus >= 0 && st.focus !== i) || q.x < -20 || q.x > W + 20 || q.y < 120 || q.y > H - 40;   // focus mode or out of view: hide the card
        el.style.opacity = off ? 0 : e.toFixed(2); el.style.visibility = off || e < 0.02 ? "hidden" : ""; el.style.zIndex = 200 + Math.round(q.z * 100);
      });
      const o = st.sel && st.orbs.find(x => x.a.id === st.sel);
      if (!o) { panel.hidden = true; return; }
      panel.hidden = false;
      const pw = panel.offsetWidth || 260, ph = panel.offsetHeight || 160;
      let x = o.x + 14, y = o.y - ph - 14;                                       // above the orb, so its neighbours stay visible
      if (y < 90) y = o.y + 18;
      if (x + pw > W - 10) x = o.x - pw - 18;
      panel.style.transform = `translate3d(${clamp(x, 10, W - pw - 10).toFixed(0)}px,${clamp(y, 90, H - ph - 70).toFixed(0)}px,0)`;
    }

    function camera(dt){
      const g = st.goal;
      if (!g) return;
      const k = 1 - Math.exp(-dt * (g.speed || 3.2)), dy = ((g.yaw - st.yaw + Math.PI) % TAU + TAU) % TAU - Math.PI;
      st.yaw += dy * k; st.pitch += (g.pitch - st.pitch) * k; st.zoom += (g.zoom - st.zoom) * k; st.tx += (g.tx - st.tx) * k; st.tz += (g.tz - st.tz) * k;
      if (Math.abs(dy) + Math.abs(g.pitch - st.pitch) + Math.abs(g.zoom - st.zoom) + Math.abs(g.tx - st.tx) + Math.abs(g.tz - st.tz) < 0.002) { Object.assign(st, {yaw: g.yaw, pitch: g.pitch, zoom: g.zoom, tx: g.tx, tz: g.tz}); st.goal = null; }
    }
    const active = () => page === "office" && !document.hidden && host.isConnected;
    function loop(ts){
      st.raf = 0;
      if (!active()) return;
      const dt = Math.min(0.05, ((ts - (st.last || ts)) / 1000) || 0.016); st.last = ts;
      st.t += dt; st.boot += dt; if (st.life) st.at += dt;
      camera(dt);
      if (st.life && !st.goal && !st.drag && st.focus < 0 && st.t - st.idle > 5 && st.boot > 3) st.yaw += dt * 0.035;   // slow drift
      if (ts - st.lastDraw >= 24) { draw(); st.lastDraw = ts; }                     // about 40 fps
      if (st.life || st.goal || st.drag || st.boot < 3) st.raf = requestAnimationFrame(loop);
    }
    function play(){
      if (reduced) { if (st.goal) { Object.assign(st, st.goal); st.goal = null; } draw(); return; }
      if (!st.raf && active()) { st.last = 0; st.raf = requestAnimationFrame(loop); }
    }
    function setGoal(g){ st.goal = g; st.idle = st.t; play(); }
    function flyTo(i){ st.focus = i; st.sel = null; setGoal({yaw: Math.PI / 2 - ang(i), pitch: 0.58, zoom: 1.9, tx: CEN[i].x * 0.8, tz: CEN[i].z * 0.8}); tabsOn(); }
    function reset(){ st.focus = -1; st.sel = null; setGoal({...HOME, yaw: st.yaw}); tabsOn(); }
    function zoomBy(f){ const g = st.goal || {yaw: st.yaw, pitch: st.pitch, zoom: st.zoom, tx: st.tx, tz: st.tz}; setGoal({...g, speed: 6, zoom: clamp(g.zoom * f, 0.6, 2.8)}); }
    const tabsOn = () => { tabs.forEach((b, i) => b.classList.toggle("on", i === st.focus)); cards.forEach((c, i) => c.classList.toggle("on", i === st.focus)); };

    function showAgent(){
      const o = rooms.flatMap(r => r.list).find(a => a.id === st.sel);
      if (!o) { st.sel = null; panel.hidden = true; return; }
      const info = AGENT_INFO[o.id] || [o.id, ""], room = rooms.find(r => r.list.includes(o));
      panel.innerHTML = `<button type="button" class="x" data-act="close" aria-label="Close">✕</button><span class="lab">${esc(room?.n || "")}</span><b>${esc(info[0])}</b>
        <span class="mini" style="font-family:var(--mono)">${esc(o.id)}</span><p>${esc(info[1])}</p>
        <span class="ost ${o.status}">${o.status === "running" ? "● WORKING" : o.status === "blocked" ? "WAITING FOR YOU" : "IDLE"}</span>
        <p class="mini">${o.title ? "Now: " + esc(o.title) : "No task right now."}</p><button type="button" data-act="agent" data-id="${esc(o.id)}">Open in Agents →</button>`;
    }
    const pick = (x, y) => {
      const orb = st.orbs.filter(o => Math.hypot(o.x - x, o.y - y) < o.r).sort((a, b) => b.z - a.z)[0];
      if (orb) return {orb};
      const inside = pts => { let c = false; for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) { const a = pts[i], b = pts[j]; if ((a.y > y) !== (b.y > y) && x < (b.x - a.x) * (y - a.y) / (b.y - a.y) + a.x) c = !c; } return c; };
      for (let k = st.tops.length - 1; k >= 0; k--) if (inside(st.tops[k].pts)) return {room: st.tops[k].i};
      return {};
    };
    const local = e => { const b = cv.getBoundingClientRect(); return [e.clientX - b.left, e.clientY - b.top]; };
    cv.addEventListener("pointerdown", e => {
      if (e.button) return;
      st.drag = {x: e.clientX, y: e.clientY, yaw: st.yaw, pitch: st.pitch, moved: false};
      try { cv.setPointerCapture(e.pointerId); } catch {}
    });
    cv.addEventListener("pointermove", e => {
      const d = st.drag;
      if (d) {
        const dx = e.clientX - d.x, dy = e.clientY - d.y;
        if (!d.moved && Math.hypot(dx, dy) > 4) { d.moved = true; st.goal = null; cv.classList.add("drag"); }
        if (d.moved) { st.yaw = d.yaw + dx * 0.006; st.pitch = clamp(d.pitch + dy * 0.004, 0.28, 1.2); st.idle = st.t; reduced ? draw() : play(); }
        return;
      }
      const [x, y] = local(e), h = pick(x, y), hover = h.room ?? -1, orb = h.orb?.a.id || null;
      cv.classList.toggle("hot", !!(h.orb || h.room !== undefined));
      if (hover !== st.hover || orb !== st.hoverOrb) { st.hover = hover; st.hoverOrb = orb; if (!st.raf) draw(); }
    });
    const end = e => {
      const d = st.drag; st.drag = null; cv.classList.remove("drag");
      if (!d || d.moved || e.type === "pointercancel") { play(); return; }
      const [x, y] = local(e), h = pick(x, y);
      if (h.orb) { st.sel = h.orb.a.id; showAgent(); }
      else if (h.room !== undefined) { if (st.focus === h.room) location.hash = OFFICE_ROOMS[h.room].link; else flyTo(h.room); }
      else { st.sel = null; }
      if (!st.raf) draw();
    };
    cv.addEventListener("pointerup", end); cv.addEventListener("pointercancel", end);
    cv.addEventListener("pointerleave", () => { if (st.hover >= 0 || st.hoverOrb) { st.hover = -1; st.hoverOrb = null; if (!st.raf) draw(); } });
    cv.addEventListener("wheel", e => { e.preventDefault(); zoomBy(Math.exp(-e.deltaY * 0.0012)); }, {passive: false});
    host.addEventListener("click", e => {
      const b = e.target.closest("[data-act]"); if (!b) return;
      const act = b.dataset.act;
      if (act === "room") flyTo(+b.dataset.i);
      else if (act === "reset") reset();
      else if (act === "zin") zoomBy(1.25);
      else if (act === "zout") zoomBy(0.8);
      else if (act === "close") { st.sel = null; panel.hidden = true; }
      else if (act === "agent") { location.hash = "#agents/" + b.dataset.id; }
      else if (act === "life" || act === "links") { st[act] = !st[act]; save(act, st[act]); b.setAttribute("aria-pressed", st[act]); play(); if (!st.raf) draw(); }
    });
    addEventListener("keydown", e => {
      if (page !== "office" || e.ctrlKey || e.metaKey || e.altKey || /INPUT|TEXTAREA|SELECT/.test(document.activeElement?.tagName || "") ) return;
      if (e.key >= "1" && e.key <= "6") flyTo(+e.key - 1);
      else if (e.key === "0" || e.key === "Escape") reset();
      else if (e.key === "+" || e.key === "=") zoomBy(1.25);
      else if (e.key === "-") zoomBy(0.8);
      else return;
      e.preventDefault();
    });
    document.addEventListener("visibilitychange", play);
    new ResizeObserver(size).observe(stage);
    size();

    const cardHtml = (r, i) => `<span class="onum">${i + 1}</span><b>${esc(r.n)}</b><span class="ometa">${r.list.length} AGENT${r.list.length === 1 ? "" : "S"} · <i class="${r.doing ? "on" : ""}">${r.doing} DOING</i> · ${r.next} NEXT · ${r.done} DONE</span>${r.need ? `<span class="oneed">${r.need} needs approval</span>` : ""}`;
    const memo = {};
    const put = (el, key, html) => { if (memo[key] !== html) { memo[key] = html; el.innerHTML = html; } };
    return {
      update(rs){
        rooms = rs;
        rs.forEach((r, i) => { if (memo["c" + i] !== cardHtml(r, i)) cards[i]._w = 0; put(cards[i], "c" + i, cardHtml(r, i)); cards[i].classList.toggle("live", r.live); cards[i].classList.toggle("need", r.need > 0); cards[i].setAttribute("aria-label", `${r.n}: ${r.list.length} agents, ${r.doing} doing, ${r.next} next, ${r.done} done${r.need ? `, ${r.need} needs approval` : ""}. Open the department.`); });
        const working = (S.agents || []).filter(a => a.status === "running").length;
        put(host.querySelector(".ostat"), "s", `<span class="${working ? "live" : ""}">${working ? "● " + working + " WORKING" : "TEAM IDLE"}</span>${rs[0].need ? `<span class="gold">${rs[0].need} NEED YOU</span>` : ""}<span>${rs[0].done} TASKS DONE</span>`);
        put(host.querySelector(".olist"), "l", rs.map((r, i) => `<a class="orow ${r.live ? "live" : ""} ${r.need ? "need" : ""}" href="${r.link}"><b>${i + 1} · ${esc(r.n)}</b><span class="mini" style="font-family:var(--mono)">${r.list.length} AGENTS · ${r.doing} DOING · ${r.next} NEXT · ${r.done} DONE</span>${r.need ? `<span class="mini" style="color:var(--accent)">${r.need} needs approval</span>` : ""}<span class="mini">${esc(r.list.map(a => (AGENT_INFO[a.id]?.[0] || a.id) + (a.status === "running" ? " (working)" : a.status === "blocked" ? " (waiting for you)" : "")).join(" · "))}</span></a>`).join(""));
        if (st.sel) showAgent();
        play(); if (!st.raf) draw();
      },
      // for tests in a hidden browser, where animation frames never fire: advance the clock and draw once
      step(sec = 1){ for (let k = 0; k < sec * 40; k++) { st.t += 0.025; st.boot += 0.025; if (st.life) st.at += 0.025; camera(0.025); } draw(); },
      key: k => dispatchEvent(new KeyboardEvent("keydown", {key: k}))
    };
  }
  return {mount};
})();
