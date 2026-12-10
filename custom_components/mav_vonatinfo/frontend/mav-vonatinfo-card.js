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
 *   bkk_style: false            # optional, true = BKK-style display (dark rows, white outlined text)
 *   lines:                      # optional: line codes by train number or departure time
 *     "2510": S70
 *     "08:03": G70
 */
const CARD_VERSION = "0.4.2";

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

class MavVonatinfoCard extends HTMLElement {
  setConfig(config) {
    if (!config || !config.entity) throw new Error("Add meg az entity-t (a Következő indulás szenzort).");
    this._config = { max_rows: 5, show_platform: true, show_news: true, show_header: true, show_background: true, ...config };
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    this._last = null;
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

  _render(st) {
    const c = this._config;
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
        ${c.bkk_style ? `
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
