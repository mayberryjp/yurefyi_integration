class YureFyiCard extends HTMLElement {
  setConfig(config) {
    if (!Array.isArray(config.entities) || !config.entities.length ||
        config.entities.some((entity) => typeof entity !== "string" || !entity.startsWith("sensor."))) {
      throw new Error("Provide at least one sensor entity in entities.");
    }
    this.config = config;
    this.render();
  }

  set hass(hass) {
    this._hass = hass;
    this.render();
  }

  getCardSize() {
    return Math.max(4, 3 + (this.config?.entities.length || 0));
  }

  element(tag, className, text) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text !== undefined) element.textContent = text;
    return element;
  }

  intensity(attributes) {
    const local = attributes.observed_shindo;
    const value = local == null ? attributes.max_shindo : local;
    return {
      value: value == null ? "—" : String(value),
      label: local == null ? "Maximum shindo" : "Observed shindo",
    };
  }

  formatTime(state) {
    const date = new Date(state);
    return Number.isNaN(date.getTime()) ? state : date.toLocaleString(this._hass.locale?.language);
  }

  link(className, text, url, label) {
    const link = this.element("a", className, text);
    link.setAttribute("href", url);
    link.setAttribute("target", "_blank");
    link.setAttribute("rel", "noopener noreferrer");
    link.setAttribute("aria-label", label);
    return link;
  }

  eventUrl(attributes) {
    return typeof attributes.event_id === "string" && /^\d{14}$/.test(attributes.event_id)
      ? `https://yure.fyi/${attributes.event_id}`
      : null;
  }

  render() {
    if (!this.config || !this._hass) return;
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });

    const style = this.element("style");
    style.textContent = `
      :host { display:block; container-type:inline-size; font-family:var(--paper-font-body1_-_font-family, Roboto, sans-serif);
        --yure-accent:#c84332; --yure-muted:var(--secondary-text-color, #727c70);
        --yure-line:var(--divider-color, #d6d9ce); }
      * { box-sizing:border-box; }
      ha-card { display:block; overflow:hidden; color:var(--primary-text-color, #2c342e);
        background:var(--ha-card-background, var(--card-background-color, #fcfbf7));
        border:var(--ha-card-border-width, 1px) solid var(--ha-card-border-color, var(--yure-line));
        border-radius:var(--ha-card-border-radius, 12px); box-shadow:var(--ha-card-box-shadow, none); }
      .header { display:flex; align-items:center; gap:11px; padding:16px 16px 14px; }
      .mark { width:32px; height:32px; flex:none; display:grid; place-items:center; border-radius:50%; background:var(--yure-accent); }
      .mark svg { display:block; width:27px; height:20px; }
      .brand { min-width:0; flex:1; }
      .title { margin:0; font-size:17px; font-weight:650; letter-spacing:.02em; overflow-wrap:anywhere; }
      .subtitle, .eyebrow, .metric-label, .list-title, .list-count { color:var(--yure-muted); font-size:10px; letter-spacing:.1em; text-transform:uppercase; }
      .subtitle { margin-top:3px; font-size:9px; }
      .site-link, .event-link { color:var(--primary-text-color, #2c342e); font-size:11px; text-decoration:none; }
      .site-link { flex:none; text-align:right; }
      .event-link { display:inline-block; margin-top:11px; font-size:11px; font-weight:600; }
      .row-name.event-link { display:inline; margin:0; font-size:13px; }
      .site-link:hover, .event-link:hover { text-decoration:underline; }
      .site-link:focus-visible, .event-link:focus-visible { outline:2px solid var(--yure-accent); outline-offset:3px; border-radius:2px; }
      .feature { position:relative; overflow:hidden; margin:0 12px; padding:16px; border:1px solid var(--yure-line);
        border-radius:8px; background:var(--secondary-background-color, #edf2eb); }
      .feature::after { content:""; position:absolute; width:142px; height:142px; right:-42px; top:-57px;
        border:1px solid var(--yure-accent); border-radius:50%; opacity:.12; box-shadow:0 0 0 14px var(--secondary-background-color, #edf2eb), 0 0 0 15px var(--yure-accent), 0 0 0 30px var(--secondary-background-color, #edf2eb), 0 0 0 31px var(--yure-accent); pointer-events:none; }
      .feature-top { display:flex; justify-content:space-between; gap:12px; align-items:flex-start; position:relative; z-index:1; }
      .feature-copy { min-width:0; }
      .eyebrow { display:flex; align-items:center; gap:7px; font-weight:600; }
      .eyebrow::before { content:""; width:5px; height:5px; border-radius:50%; background:var(--yure-accent); flex:none; }
      .place { font-family:Georgia, serif; font-size:23px; line-height:1.18; margin:9px 0 5px; overflow-wrap:anywhere; }
      .feature-selection, .feature-time { color:var(--yure-muted); font-size:12px; line-height:1.5; overflow-wrap:anywhere; }
      .feature-metrics { display:flex; flex-wrap:wrap; gap:24px; margin-top:16px; position:relative; z-index:1; }
      .metric-label { font-size:9px; letter-spacing:.07em; }
      .metric-value { margin-top:3px; font-size:19px; line-height:1.2; font-weight:500; font-variant-numeric:tabular-nums; }
      .intensity { flex:none; min-width:48px; padding:7px 8px; border-radius:5px; text-align:center;
        background:var(--ha-card-background, var(--card-background-color, #fcfbf7)); border:1px solid var(--yure-line); }
      .intensity .metric-label { font-size:8px; }
      .intensity .metric-value { font-size:25px; margin:2px 0 0; }
      .empty-feature { padding:8px 0; color:var(--yure-muted); font-size:13px; line-height:1.5; }
      .list-header { display:flex; justify-content:space-between; align-items:baseline; gap:12px; padding:17px 16px 9px; }
      .list-title { font-weight:650; }
      .list-count { font-size:9px; text-align:right; }
      .row { display:flex; align-items:center; gap:12px; padding:11px 16px; border-top:1px solid var(--yure-line); }
      .row-copy { flex:1; min-width:0; }
      .row-name { font-size:13px; font-weight:600; overflow-wrap:anywhere; }
      .row-detail { color:var(--yure-muted); font-size:11px; line-height:1.5; margin-top:3px; overflow-wrap:anywhere; }
      .row-metrics { display:flex; flex:none; align-items:center; gap:12px; text-align:right; }
      .row-magnitude { color:var(--yure-muted); font-size:11px; white-space:nowrap; }
      .badge { min-width:32px; padding:6px; border:1px solid var(--yure-line); border-radius:4px;
        background:var(--secondary-background-color, #f1f3eb); text-align:center; font-size:13px; font-weight:600; }
      .badge-label { display:block; margin-top:2px; color:var(--yure-muted); font-size:8px; font-weight:400; text-transform:uppercase; }
      .row-status { color:var(--yure-muted); font-size:12px; }
      .footer { padding:11px 16px 14px; border-top:1px solid var(--yure-line); color:var(--yure-muted); font-size:10px; line-height:1.5; }
      @container (max-width:320px) { .header { flex-wrap:wrap; } .feature { padding:13px; } .place { font-size:20px; }
        .row { align-items:flex-start; } .row-metrics { gap:6px; } }
    `;

    const card = this.element("ha-card");
    const header = this.element("div", "header");
    const mark = this.element("span", "mark");
    mark.setAttribute("aria-hidden", "true");
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 64 40");
    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute("d", "M2 23h13l6-14 10 26 8-20 5 8h18");
    path.setAttribute("fill", "none");
    path.setAttribute("stroke", "#fff");
    path.setAttribute("stroke-width", "3");
    svg.append(path);
    mark.append(svg);
    const brand = this.element("div", "brand");
    brand.append(this.element("h2", "title", this.config.title || "Yure FYI"));
    brand.append(this.element("div", "subtitle", "Japan · Earthquake monitor"));
    header.append(mark, brand, this.link("site-link", "Open atlas ↗", "https://yure.fyi/", "Open Yure FYI atlas (opens in a new tab)"));
    card.append(header);

    const entries = this.config.entities.map((id) => {
      const state = this._hass.states[id];
      const available = state && state.state !== "unavailable" && state.state !== "unknown";
      const timestamp = available ? Date.parse(state.state) : NaN;
      return { id, state, available, timestamp };
    });
    const latest = entries.reduce((result, entry) =>
      Number.isFinite(entry.timestamp) && (!result || entry.timestamp > result.timestamp) ? entry : result, null);
    const feature = this.element("section", "feature");
    if (latest) {
      const attrs = latest.state.attributes || {};
      const intensity = this.intensity(attrs);
      const top = this.element("div", "feature-top");
      const copy = this.element("div", "feature-copy");
      copy.append(this.element("div", "eyebrow", "Latest matching earthquake"));
      copy.append(this.element("div", "place", attrs.epicenter || "Epicenter unavailable"));
      copy.append(this.element("div", "feature-selection", attrs.friendly_name || latest.id));
      const reading = this.element("div", "intensity");
      reading.append(this.element("div", "metric-label", intensity.label === "Observed shindo" ? "Observed" : "Maximum"));
      reading.append(this.element("div", "metric-value", intensity.value));
      reading.append(this.element("div", "metric-label", "Shindo"));
      reading.setAttribute("aria-label", `${intensity.label}: ${intensity.value}`);
      top.append(copy, reading);
      const metrics = this.element("div", "feature-metrics");
      const magnitude = this.element("div");
      magnitude.append(this.element("div", "metric-label", "Magnitude"));
      magnitude.append(this.element("div", "metric-value", attrs.magnitude == null ? "—" : `M ${attrs.magnitude}`));
      const occurred = this.element("div");
      occurred.append(this.element("div", "metric-label", "Occurred"));
      occurred.append(this.element("div", "feature-time", this.formatTime(latest.state.state)));
      metrics.append(magnitude, occurred);
      feature.append(top, metrics);
      const eventUrl = this.eventUrl(attrs);
      if (eventUrl) feature.append(this.link("event-link", "View earthquake ↗", eventUrl, "View earthquake on Yure FYI (opens in a new tab)"));
    } else {
      feature.append(this.element("div", "eyebrow", "Latest matching earthquake"));
      feature.append(this.element("div", "empty-feature", "No dated earthquake available from the selected sensors."));
    }
    card.append(feature);

    const listHeader = this.element("div", "list-header");
    listHeader.append(this.element("div", "list-title", "By selection"));
    listHeader.append(this.element("div", "list-count", `${entries.length} sensor${entries.length === 1 ? "" : "s"}`));
    card.append(listHeader);
    for (const { id, state, available } of entries) {
      const attrs = state?.attributes || {};
      const row = this.element("div", "row");
      const copy = this.element("div", "row-copy");
      const eventUrl = available ? this.eventUrl(attrs) : null;
      const name = attrs.friendly_name || id;
      copy.append(eventUrl
        ? this.link("row-name event-link", `${name} ↗`, eventUrl, `View ${name} earthquake on Yure FYI (opens in a new tab)`)
        : this.element("div", "row-name", name));
      if (!available) {
        const status = !state ? "Entity not found" : state.state === "unavailable"
          ? "Unavailable — earthquake data may be out of date."
          : "No matching earthquake in the available history.";
        copy.append(this.element("div", "row-detail row-status", status));
      } else {
        const detail = [attrs.epicenter || "Epicenter unavailable", this.formatTime(state.state)].join(" · ");
        copy.append(this.element("div", "row-detail", detail));
        const intensity = this.intensity(attrs);
        const metrics = this.element("div", "row-metrics");
        metrics.append(this.element("span", "row-magnitude", attrs.magnitude == null ? "M —" : `M ${attrs.magnitude}`));
        const badge = this.element("span", "badge");
        badge.append(this.element("span", "", intensity.value));
        badge.append(this.element("span", "badge-label", intensity.label === "Observed shindo" ? "Local" : "Max"));
        badge.setAttribute("title", intensity.label);
        badge.setAttribute("aria-label", `${intensity.label}: ${intensity.value}`);
        metrics.append(badge);
        row.append(copy, metrics);
      }
      if (!available) row.append(copy);
      card.append(row);
    }
    card.append(this.element("div", "footer", "Each sensor shows its latest matching earthquake; selections may refer to different events."));
    this.shadowRoot.replaceChildren(style, card);
  }
}

customElements.define("yure-fyi-card", YureFyiCard);
window.customCards = window.customCards || [];
window.customCards.push({
  type: "yure-fyi-card",
  name: "Yure FYI",
  description: "Latest matching earthquakes from Yure FYI sensors.",
});
