/*
 * MÁV Vonatinfó card – bundled with the mav_vonatinfo integration.
 *
 *   type: custom:mav-vonatinfo-card
 *   entity: sensor.budapest_nyugati_fot_next_departure
 *   title: Reggeli vonatok      # optional
 *   max_rows: 4                 # optional
 *   show_platform: true         # optional
 *   show_news: true             # optional, MÁVINFORM notices under the list
 *   show_header: true           # optional, false hides the title row
 *   show_background: true       # optional, false = transparent card (no background, border, shadow)
 *   style: default              # optional: default | bkk | bkk_led | bkk_futar
 *                               #   bkk       = dark rows, white outlined text (same as bkk_style: true)
 *                               #   bkk_led   = amber LED stop display (minutes until departure)
 *                               #   bkk_futar = blue FUTÁR passenger-info screen (minutes, platform)
 *   bkk_style: false            # optional, legacy alias of style: bkk
 *   lines:                      # optional: line codes by train number or departure time
 *     "2510": S70
 *     "08:03": G70
 */
const CARD_VERSION = "0.5.0";

const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

const lineColor = (l) => {
  const p = (l || "").trim().charAt(0).toUpperCase();
  if (p === "G") return "#ef8f00";
  if (p === "Z") return "#2e7d32";
  if (p === "S") return "#1e88e5";
  return "#6d4c9f";
};

const typeColor = (t) => {
  const raw = t || "";
  const s = raw.toLowerCase();
  if (/gyors|expressz|sebes/.test(s)) return "#ef8f00";
  if (/zónázó/.test(s)) return "#2e7d32";
  if (/személy/.test(s) || !raw) return "#1e88e5";
  // IC, EC, railjet and named long-distance trains (CÍVIS, LATORCA, …)
  if (/\bic\b|\bec\b|\ben\b|railjet|intercity|eurocity/.test(s) || /[A-ZÁÉÍÓÖŐÚÜŰ]{3,}/.test(raw)) return "#c62828";
  return "#1e88e5";
};

// Short code for the LED / FUTÁR line column when no `lines` mapping is given
const typeShort = (t, num) => {
  const raw = (t || "").trim();
  const s = raw.toLowerCase();
  if (!raw) return String(num || "");
  if (/^[a-z]{1,3}\d{1,3}$/i.test(raw)) return raw.toUpperCase(); // S70, G43, Z70
  if (/railjet/.test(s)) return "RJ";
  if (/\bic\b|intercity/.test(s)) return "IC";
  if (/\bec\b|eurocity/.test(s)) return "EC";
  if (/\ben\b|euronight/.test(s)) return "EN";
  if (/expressz/.test(s)) return "EX";
  if (/sebes/.test(s)) return "SEB";
  if (/gyors/.test(s)) return "GY";
  if (/zónázó/.test(s)) return "Z";
  if (/személy/.test(s)) return "SZ";
  return raw.slice(0, 4).toUpperCase();
};

const STYLES = ["default", "bkk", "bkk_led", "bkk_futar"];

class MavVonatinfoCard extends HTMLElement {
  setConfig(config) {
    if (!config || !config.entity) throw new Error("Add meg az entity-t (a Következő indulás szenzort).");
    const style = config.style ? String(config.style).toLowerCase() : config.bkk_style ? "bkk" : "default";
    if (!STYLES.includes(style)) throw new Error(`Ismeretlen style: ${config.style} (${STYLES.join(" | ")})`);
    this._config = { max_rows: 5, show_platform: true, show_news: true, show_header: true, show_background: true, ...config, style };
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    this._last = null;
  }

  // The LED / FUTÁR styles count down in minutes, so re-render when the minute changes
  connectedCallback() {
    if (this._timer) return;
    this._timer = setInterval(() => {
      if (!this._config || !["bkk_led", "bkk_futar"].includes(this._config.style) || !this._hass) return;
      const m = this._nowMin();
      if (m === this._renderedMin) return;
      this._render(this._hass.states[this._config.entity]);
    }, 15000);
  }

  disconnectedCallback() {
    clearInterval(this._timer);
    this._timer = null;
  }

  // Current time as minutes since midnight in Home Assistant's time zone
  _nowMin() {
    let h, m;
    try {
      const parts = new Intl.DateTimeFormat("en-GB", {
        timeZone: this._hass?.config?.time_zone || undefined, hour: "2-digit", minute: "2-digit", hourCycle: "h23",
      }).formatToParts(new Date());
      h = +parts.find((p) => p.type === "hour").value;
      m = +parts.find((p) => p.type === "minute").value;
    } catch (e) {
      const d = new Date();
      h = d.getHours();
      m = d.getMinutes();
    }
    return h * 60 + m;
  }

  _clock() {
    const n = this._nowMin();
    return `${String(Math.floor(n / 60)).padStart(2, "0")}:${String(n % 60).padStart(2, "0")}`;
  }

  // Minutes until a "HH:MM" departure (handles midnight)
  _minsUntil(hhmm) {
    const m = /^(\d{1,2}):(\d{2})/.exec(hhmm || "");
    if (!m) return null;
    let diff = +m[1] * 60 + +m[2] - this._nowMin();
    if (diff < -720) diff += 1440;
    else if (diff > 720) diff -= 1440;
    return diff;
  }

  set hass(hass) {
    this._hass = hass;
    const st = hass.states[this._config.entity];
    const key = st
      ? st.last_updated + JSON.stringify(st.attributes.departures || []) + JSON.stringify(st.attributes.news || [])
      : "none";
    if (key === this._last) return;
    this._last = key;
    this._render(st);
  }

  getCardSize() {
    return 2 + (this._config?.max_rows || 5);
  }

  static getStubConfig(hass) {
    const entity = Object.keys(hass.states).find(
      (e) => e.startsWith("sensor.") && Array.isArray(hass.states[e].attributes.departures)
    );
    return { entity: entity || "" };
  }

  _line(d) {
    const map = this._config.lines || {};
    return map[d.train_number] ?? map[d.departure] ?? null;
  }

  _status(delay) {
    if (delay > 0) {
      const bad = delay >= 5;
      return `<span class="pill ${bad ? "bad" : "warn"}">+${delay} perc</span>`;
    }
    if (delay < 0) return `<span class="pill ok">${delay} perc</span>`;
    return `<span class="pill ok">Pontos</span>`;
  }

  _news(a) {
    if (!this._config.show_news || a.active === false || !Array.isArray(a.news)) return "";
    if (!a.news.length) return `<div class="ok-line">✓ Nincs ismert zavar a vonalon</div>`;
    return a.news
      .slice(0, 2)
      .map((n) => {
        const t = n.published ? new Date(n.published) : null;
        const when = t && !isNaN(t) ? t.toLocaleTimeString("hu-HU", { hour: "2-digit", minute: "2-digit" }) : "";
        // only http(s) links, so a bad feed entry can't inject javascript: URLs
        const link = typeof n.link === "string" && /^https?:\/\//i.test(n.link) ? n.link : null;
        const inner = `<ha-icon icon="mdi:alert"></ha-icon><div><b>MÁVINFORM${when ? " " + esc(when) : ""}:</b> ${esc(n.title)}${link ? ' <u>Részletek ›</u>' : ""}</div>`;
        return link
          ? `<a class="news" href="${esc(link)}" target="_blank" rel="noopener noreferrer">${inner}</a>`
          : `<div class="news">${inner}</div>`;
      })
      .join("");
  }

  // Rows shared by the LED / FUTÁR styles: [{line, dest, mins, time, delay, platform}] or a message
  _boardRows(st) {
    const c = this._config;
    if (!st) return { msg: `Nem található: ${c.entity}` };
    const a = st.attributes;
    if (a.active === false) return { msg: "Most nincs lekérdezés" };
    const deps = (a.departures || []).slice(0, c.max_rows);
    if (!deps.length) return { msg: "Most nincs induló vonat" };
    return {
      rows: deps.map((d) => {
        const time = d.departure_expected || d.departure;
        return {
          line: String(this._line(d) ?? typeShort(d.train_type, d.train_number)),
          tip: `${d.train_number} ${d.train_type || ""}`.trim(),
          dest: d.destination || a.to_station || "",
          mins: this._minsUntil(time),
          time,
          delay: d.delay || 0,
          platform: d.platform,
        };
      }),
    };
  }

  _boardNews(st) {
    const a = st?.attributes;
    if (!this._config.show_news || !a || a.active === false || !Array.isArray(a.news) || !a.news.length) return null;
    const n = a.news[0];
    const text = a.news.slice(0, 3).map((x) => x.title).filter(Boolean).join("   ***   ");
    const link = typeof n.link === "string" && /^https?:\/\//i.test(n.link) ? n.link : null;
    return { text, link, secs: Math.max(12, Math.round(text.length * 0.22)) };
  }

  _ticker(news, cls) {
    if (!news) return "";
    const inner = `<span style="animation-duration:${news.secs}s">${esc(news.text)}</span>`;
    return news.link
      ? `<a class="${cls}" href="${esc(news.link)}" target="_blank" rel="noopener noreferrer">${inner}</a>`
      : `<div class="${cls}">${inner}</div>`;
  }

  /* Amber LED stop display (BKK megállói kijelző) */
  _renderLed(st) {
    const c = this._config;
    this._renderedMin = this._nowMin();
    const a = st?.attributes || {};
    const b = this._boardRows(st);
    const rows = b.msg
      ? `<div class="r"><span class="d full">${esc(b.msg)}</span></div>`
      : b.rows
          .map((r) => {
            let when;
            if (r.mins === null || r.mins >= 60) when = esc(r.time);
            else if (r.mins <= 0) when = `<span class="now">⇦</span>`;
            else when = `${r.mins}'`;
            const late = r.delay > 0 ? `<span class="late">+${r.delay}</span>` : "";
            return `<div class="r" title="${esc(r.tip)}"><span class="l">${esc(r.line)}</span><span class="d">${esc(r.dest)}</span>${late}<span class="m">${when}</span></div>`;
          })
          .join("");
    const news = this._boardNews(st);
    const ticker = news ? `<div class="r tkr"><span class="l">**</span>${this._ticker(news, "tk")}</div>` : "";
    const station = c.title || a.from_station || "";
    const head = c.show_header === false ? "" : `<div class="labels"><span>Vonat</span><span>Irány</span><span>Indulás <small>(perc)</small></span></div>`;
    const foot = c.show_header === false ? "" : `<div class="foot"><span>${esc(station)}</span><span>${this._clock()}</span></div>`;

    this.shadowRoot.innerHTML = `
      <style>
        ha-card { padding:0; overflow:hidden; background:#2a2c2e; border:0; border-radius:var(--ha-card-border-radius, 10px); }
        .box { padding:8px 10px 6px; }
        .labels, .r { display:grid; grid-template-columns: 3.4em 1fr auto auto; column-gap:.6em; align-items:center; }
        .labels { color:#fff; font:600 11px/1.2 system-ui, sans-serif; padding:0 8px 4px; }
        .labels span:last-child { grid-column: 3 / span 2; text-align:right; }
        .labels small { font-size:9px; opacity:.8; }
        .led { position:relative; background:#0a0a0a; border-radius:3px; padding:5px 8px; overflow:hidden;
               box-shadow: inset 0 0 0 2px #111, inset 0 0 18px rgba(0,0,0,.9); }
        .led::after { content:""; position:absolute; inset:0; pointer-events:none;
               background-image: radial-gradient(circle, transparent 0.85px, rgba(0,0,0,.6) 1.25px); background-size:3px 3px; }
        .r { color:#ff9419; font:700 18px/1.3 "DejaVu Sans Mono", Consolas, "Courier New", monospace; letter-spacing:.02em;
             text-shadow: 0 0 3px rgba(255,148,25,.75), 0 0 9px rgba(255,120,0,.35); white-space:nowrap; }
        .l { overflow:hidden; text-overflow:clip; }
        .d { overflow:hidden; text-overflow:ellipsis; min-width:0; }
        .d.full { grid-column: 1 / -1; }
        .late { font-size:13px; opacity:.85; }
        .m { grid-column:4; text-align:right; min-width:2.4em; }
        .now { animation: blink 1s steps(1) infinite; }
        @keyframes blink { 50% { opacity:0; } }
        .tkr { grid-template-columns: 3.4em 1fr; }
        .tk { display:block; overflow:hidden; white-space:nowrap; color:inherit; text-decoration:none; }
        .tk span { display:inline-block; padding-left:100%; animation: mq linear infinite; }
        @keyframes mq { to { transform: translateX(-100%); } }
        .foot { display:flex; justify-content:space-between; color:#fff; font:700 12px/1.2 system-ui, sans-serif; padding:5px 8px 0; }
      </style>
      <ha-card><div class="box">${head}<div class="led">${rows}${ticker}</div>${foot}</div></ha-card>`;
  }

  /* Blue FUTÁR passenger-information screen (BKK utastájékoztató képernyő) */
  _renderFutar(st) {
    const c = this._config;
    this._renderedMin = this._nowMin();
    const a = st?.attributes || {};
    const b = this._boardRows(st);
    const plat = c.show_platform !== false;
    const rows = b.msg
      ? `<div class="r"><span class="d full">${esc(b.msg)}</span></div>`
      : b.rows
          .map((r) => {
            let when;
            if (r.mins === null || r.mins >= 60) when = esc(r.time);
            else if (r.mins <= 0) when = `<span class="dots"><i></i><i></i></span>`;
            else when = `${r.mins}'`;
            const late = r.delay > 0 ? `<span class="late">+${r.delay} perc</span>` : "";
            return `<div class="r" title="${esc(r.tip)}">
              <span class="ln"><span class="ic" style="background:${lineColor(r.line)}"><ha-icon icon="mdi:train"></ha-icon></span><span class="bd">${esc(r.line)}</span></span>
              <span class="d"><span class="dt">${esc(r.dest)}</span>${late}</span>
              <span class="m">${when}</span>
              ${plat ? `<span class="p">${esc(r.platform || "")}</span>` : ""}
            </div>`;
          })
          .join("");
    const news = this._boardNews(st);
    const station = c.title || a.from_station || "Vonatok";
    const head = c.show_header === false ? "" : `
      <div class="top"><span class="st">${esc(station)}</span><span class="clk">${this._clock()}</span></div>
      <div class="r cols"><span>Vonal<small>Line</small></span><span>Célállomás<small>Destination</small></span>
        <span class="m">Indul (perc)<small>Departs</small></span>${plat ? `<span class="p">Vágány<small>Platform</small></span>` : ""}</div>`;

    this.shadowRoot.innerHTML = `
      <style>
        ha-card { padding:0; overflow:hidden; background:#16228a; border:0; color:#fff;
                  border-radius:var(--ha-card-border-radius, 10px); font-family: "Segoe UI", Roboto, system-ui, sans-serif; }
        .top { display:flex; align-items:center; gap:10px; padding:10px 14px 6px; }
        .st { flex:1; font-size:22px; font-weight:700; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
        .clk { font-size:20px; font-weight:600; }
        .r { display:grid; grid-template-columns: ${plat ? "88px minmax(0,1fr) 58px 50px" : "88px minmax(0,1fr) 58px"}; column-gap:8px;
             align-items:center; padding:6px 14px; font-size:17px; font-weight:700; }
        .rows .r:nth-child(odd) { background:#2d40b0; }
        .rows .r:nth-child(even) { background:#2537a2; }
        .cols { font-size:11px; font-weight:600; padding:2px 14px 4px; line-height:1.1; background:none !important; }
        .cols small { display:block; font-size:9px; font-style:italic; opacity:.75; font-weight:400; }
        .ln { display:flex; align-items:center; gap:5px; }
        .ic { width:20px; height:20px; border-radius:50%; display:inline-flex; align-items:center; justify-content:center; flex:none; }
        .ic ha-icon { --mdc-icon-size:14px; color:#fff; }
        .bd { background:#f3e27c; color:#1a1a1a; font-size:13px; font-weight:800; padding:2px 6px; border-radius:3px;
              min-width:2.2em; text-align:center; max-width:3.6em; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
        .d { display:flex; align-items:center; min-width:0; white-space:nowrap; }
        .dt { overflow:hidden; text-overflow:ellipsis; min-width:0; }
        .d.full { grid-column: 1 / -1; font-weight:600; }
        .late { flex:none; margin-left:8px; font-size:11px; font-weight:700; color:#1a1a1a; background:#ffb300; padding:1px 6px; border-radius:3px; vertical-align:middle; }
        .m, .p { text-align:right; white-space:nowrap; }
        .dots { display:inline-flex; gap:4px; }
        .dots i { width:12px; height:12px; border-radius:50%; background:#2ecc40; box-shadow:0 0 6px #2ecc40; animation: blink 1.2s steps(1) infinite; }
        @keyframes blink { 50% { opacity:.25; } }
        .tk { display:block; overflow:hidden; white-space:nowrap; background:#fff; color:#16228a; text-decoration:none;
              font-size:13px; font-weight:700; padding:5px 0; }
        .tk span { display:inline-block; padding-left:100%; animation: mq linear infinite; }
        @keyframes mq { to { transform: translateX(-100%); } }
      </style>
      <ha-card>${head}<div class="rows">${rows}</div>${this._ticker(news, "tk")}</ha-card>`;
  }

  _render(st) {
    const c = this._config;
    if (c.style === "bkk_led") return this._renderLed(st);
    if (c.style === "bkk_futar") return this._renderFutar(st);
    let body;
    if (!st) {
      body = `<div class="empty">Nem található: ${esc(c.entity)}</div>`;
    } else {
      const a = st.attributes;
      const deps = (a.departures || []).slice(0, c.max_rows);
      const title =
        c.title || (a.to_station ? `${a.from_station} → ${a.to_station}` : a.from_station || "Vonatok");
      let rows;
      if (a.active === false) {
        rows = `<div class="empty">Most nincs lekérdezés (az időablakon kívül).</div>`;
      } else if (!deps.length) {
        rows = `<div class="empty">Most nincs induló vonat.</div>`;
      } else {
        rows = deps
          .map((d) => {
            const late = d.delay && d.delay !== 0;
            const time = late
              ? `<span class="old">${esc(d.departure)}</span><span class="new ${d.delay >= 5 ? "bad" : "warn"}">${esc(d.departure_expected)}</span>`
              : `<span class="new">${esc(d.departure)}</span>`;
            const where = a.to_station
              ? `${esc(a.to_station)}${d.arrival_expected ? ` <span class="dim">${esc(d.arrival_expected)}</span>` : ""}`
              : esc(d.destination || "");
            const plat = c.show_platform && d.platform ? `<span class="dim"> · ${esc(d.platform)}. vágány</span>` : "";
            return `<div class="row">
              <div class="time">${time}</div>
              ${(() => {
                const line = this._line(d);
                const tip = `${d.train_number} ${d.train_type || ""}`.trim();
                return line
                  ? `<span class="badge" style="background:${lineColor(String(line))}" title="${esc(tip)}">${esc(line)}</span>`
                  : `<span class="badge" style="background:${typeColor(d.train_type)}" title="${esc(tip)}">${esc(d.train_type || d.train_number)}</span>`;
              })()}
              <div class="where">${where}${plat}</div>
              ${this._status(d.delay || 0)}
            </div>`;
          })
          .join("");
      }
      const upd = a.updated ? `<div class="upd">frissítve ${esc(String(a.updated).slice(11, 16))}</div>` : "";
      const head = c.show_header === false
        ? ""
        : `<div class="head"><ha-icon icon="mdi:train"></ha-icon><span>${esc(title)}</span>${upd}</div>`;
      body = `${head}<div class="${head ? "" : "nohead"}">${rows}${this._news(a)}</div>`;
    }

    this.shadowRoot.innerHTML = `
      <style>
        ha-card { padding: 16px; }
        ${c.show_background === false
          ? "ha-card { background: none; box-shadow: none; border: none; --ha-card-border-width: 0; --ha-card-box-shadow: none; }"
          : ""}
        .head { display:flex; align-items:center; gap:8px; font-size:16px; font-weight:500; margin-bottom:6px; }
        .head ha-icon { color: var(--primary-color); --mdc-icon-size: 20px; }
        .upd { margin-left:auto; font-size:11px; opacity:.55; font-weight:400; }
        .row { display:flex; align-items:center; gap:12px; padding:8px 0; border-top:1px solid var(--divider-color, rgba(127,127,127,.2)); }
        .time { min-width:92px; white-space:nowrap; }
        .old { font-size:13px; opacity:.5; text-decoration:line-through; margin-right:6px; }
        .new { font-size:19px; font-weight:500; }
        .new.warn { color: var(--warning-color, #ef8f00); }
        .new.bad { color: var(--error-color, #db4437); }
        .badge { color:#fff; font-size:11px; font-weight:700; padding:2px 8px; border-radius:999px; white-space:nowrap; max-width:110px; overflow:hidden; text-overflow:ellipsis; }
        .where { flex:1; font-size:13px; min-width:0; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
        .dim { opacity:.6; }
        .pill { font-size:11.5px; padding:3px 9px; border-radius:999px; white-space:nowrap; }
        .pill.ok { background: rgba(76,175,80,.16); color: var(--success-color, #43a047); }
        .pill.warn { background: rgba(255,152,0,.16); color: var(--warning-color, #ef8f00); }
        .pill.bad { background: rgba(244,67,54,.16); color: var(--error-color, #db4437); }
        .empty { opacity:.65; padding:8px 0; }
        .nohead > .row:first-child { border-top: none; padding-top: 0; }
        .news { display:flex; gap:8px; align-items:flex-start; margin-top:8px; padding:8px 10px; border-radius:12px;
                background: rgba(255,152,0,.16); color: var(--warning-color, #ef8f00); font-size:12.5px; line-height:1.35;
                text-decoration:none; }
        .news ha-icon { --mdc-icon-size:18px; flex:none; }
        .ok-line { margin-top:8px; font-size:12px; opacity:.55; }
        ${c.style === "bkk" ? `
        /* BKK-style display: transparent card, dark rows, white outlined text */
        ha-card { padding:0 !important; background:transparent !important; box-shadow:none !important;
                  border:0 !important; border-radius:0 !important; color:#fff; }
        .head, .time, .where, .empty, .news, .ok-line {
          color:#fff; text-shadow:-1px -1px 0 #000, 1px -1px 0 #000, -1px 1px 0 #000, 1px 1px 0 #000; }
        .row { box-sizing:border-box; min-height:34px; margin:0 0 2px; padding:6px 8px; gap:9px;
               background:rgba(0,0,0,.76); border:0; color:#fff; }
        .time, .where { font-weight:700; }
        .time { min-width:76px; }
        .new { font-size:16px; font-weight:700; }
        .old { color:#fff; }
        .where { font-size:12px; }
        .dim { color:#fff; opacity:.8; }
        .badge { border-radius:2px; padding:3px 7px; font-size:10px; }
        .pill { border-radius:2px; padding:3px 6px; font-weight:700; font-size:10px; }
        .empty { padding:7px 8px; margin-bottom:2px; background:rgba(0,0,0,.68); font-weight:700; opacity:1; }
        .news { margin-top:2px; padding:7px 8px; border-radius:0; background:rgba(0,0,0,.68); }
        .ok-line { margin-top:2px; padding:7px 8px; background:rgba(0,0,0,.45); opacity:1; }
        .nohead > .row:first-child { padding-top:6px; }` : ""}
      </style>
      <ha-card>${body}</ha-card>`;
  }
}

if (!customElements.get("mav-vonatinfo-card")) {
  customElements.define("mav-vonatinfo-card", MavVonatinfoCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "mav-vonatinfo-card",
    name: "MÁV Vonatinfó",
    description: "Következő vonatok egy állomásról, késéssel és vágánnyal.",
    preview: false,
  });
  console.info(`%c MAV-VONATINFO-CARD %c ${CARD_VERSION} `, "background:#1e88e5;color:#fff", "");
}
