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
    return Math.max(2, (this.config?.entities.length || 1) * 2);
  }

  render() {
    if (!this.config || !this._hass) return;
    const card = document.createElement("ha-card");
    card.header = this.config.title || "Yure FYI";
    const content = document.createElement("div");
    content.style.cssText = "padding:0 16px 16px;display:grid;gap:12px";
    for (const id of this.config.entities) {
      const state = this._hass.states[id];
      const section = document.createElement("section");
      section.style.cssText = "border-top:1px solid var(--divider-color);padding-top:10px";
      const title = document.createElement("strong");
      title.textContent = state?.attributes.friendly_name || id;
      section.append(title);
      const details = document.createElement("div");
      if (!state) {
        details.textContent = "Entity not found";
      } else if (state.state === "unavailable") {
        details.textContent = "Unavailable — earthquake data may be out of date.";
      } else if (state.state === "unknown") {
        details.textContent = "No matching earthquake in the available history.";
      } else {
        const attrs = state.attributes;
        const local = attrs.observed_shindo;
        const shindo = local == null ? attrs.max_shindo : local;
        const date = new Date(state.state);
        const when = Number.isNaN(date.getTime()) ? state.state : date.toLocaleString(this._hass.locale?.language);
        details.textContent = [
          shindo == null ? null : `${local == null ? "Maximum" : "Observed"} shindo ${String(shindo).replace("_lower", "-").replace("_upper", "+")}`,
          attrs.magnitude == null ? null : `M ${attrs.magnitude}`,
          attrs.epicenter || null,
          when,
        ].filter(Boolean).join(" · ");
      }
      details.style.cssText = "margin-top:4px;color:var(--secondary-text-color)";
      section.append(details);
      content.append(section);
    }
    card.append(content);
    this.replaceChildren(card);
  }
}

customElements.define("yure-fyi-card", YureFyiCard);
window.customCards = window.customCards || [];
window.customCards.push({
  type: "yure-fyi-card",
  name: "Yure FYI",
  description: "Latest matching earthquakes from Yure FYI sensors.",
});
