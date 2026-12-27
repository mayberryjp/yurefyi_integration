const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");

class Element {
  constructor() {
    this.children = [];
    this.attributes = {};
    this.textContent = "";
    this.className = "";
  }
  append(...children) { this.children.push(...children); }
  replaceChildren(...children) { this.children = children; }
  setAttribute(name, value) { this.attributes[name] = value; }
  attachShadow() { this.shadowRoot = new Element(); return this.shadowRoot; }
}

const registry = {};
const context = {
  HTMLElement: Element,
  document: {
    createElement: () => new Element(),
    createElementNS: () => new Element(),
  },
  customElements: { define: (name, value) => { registry[name] = value; } },
  window: {},
};
vm.runInNewContext(fs.readFileSync(path.join(__dirname, "..", "www", "yure-fyi-card.js"), "utf8"), context);

function find(element, className) {
  if (element.className.split(" ").includes(className)) return element;
  for (const child of element.children) {
    const result = find(child, className);
    if (result) return result;
  }
}

function all(element, className) {
  return [
    ...(element.className.split(" ").includes(className) ? [element] : []),
    ...element.children.flatMap((child) => all(child, className)),
  ];
}

test("validates the card configuration", () => {
  const card = new registry["yure-fyi-card"]();
  assert.equal(card.getCardSize(), 4);
  assert.throws(() => card.setConfig({ entities: [] }), /at least one/);
  assert.throws(() => card.setConfig({ entities: ["light.foo"] }), /sensor/);
});

test("shows the latest sensor without merging separate earthquakes", () => {
  const card = new registry["yure-fyi-card"]();
  card.setConfig({ entities: ["sensor.tokyo", "sensor.osaka"], title: "My earthquakes" });
  card.hass = {
    locale: { language: "en" },
    states: {
      "sensor.tokyo": {
        state: "2026-01-01T00:00:00Z",
        attributes: { friendly_name: "Tokyo", event_id: "20260101000000", observed_shindo: "5", max_shindo: "6", magnitude: 5, epicenter: "<b>Bay</b>" },
      },
      "sensor.osaka": {
        state: "2026-01-02T00:00:00Z",
        attributes: { friendly_name: "Osaka", event_id: "20260102000000", max_shindo: "3", magnitude: 2.5, epicenter: "Osaka Bay" },
      },
    },
  };
  assert.equal(find(card.shadowRoot, "title").textContent, "My earthquakes");
  assert.equal(find(card.shadowRoot, "place").textContent, "Osaka Bay");
  assert.equal(find(card.shadowRoot, "intensity").attributes["aria-label"], "Maximum shindo: 3");
  const rows = all(card.shadowRoot, "row");
  assert.equal(rows.length, 2);
  assert.match(find(rows[0], "row-detail").textContent, /<b>Bay<\/b>/);
  assert.equal(find(rows[0], "badge").attributes["aria-label"], "Observed shindo: 5");
  assert.equal(find(rows[1], "badge").attributes["aria-label"], "Maximum shindo: 3");
  assert.equal(find(card.shadowRoot, "site-link").attributes.href, "https://yure.fyi/");
  assert.equal(find(find(card.shadowRoot, "feature"), "event-link").attributes.href, "https://yure.fyi/20260102000000");
  assert.equal(find(rows[0], "event-link").attributes.href, "https://yure.fyi/20260101000000");
  assert.equal(find(rows[1], "event-link").attributes.href, "https://yure.fyi/20260102000000");
  assert.match(find(rows[0], "event-link").attributes["aria-label"], /Tokyo earthquake/);
  for (const link of [find(card.shadowRoot, "site-link"), ...all(card.shadowRoot, "event-link")]) {
    assert.equal(link.attributes.target, "_blank");
    assert.equal(link.attributes.rel, "noopener noreferrer");
  }
  assert.equal(context.window.customCards[0].name, "Yure FYI");
});

test("does not construct event links from missing, unsafe or unavailable IDs", () => {
  const card = new registry["yure-fyi-card"]();
  card.setConfig({ entities: ["sensor.unsafe", "sensor.missing", "sensor.offline"] });
  card.hass = {
    states: {
      "sensor.unsafe": { state: "2026-01-01T00:00:00Z", attributes: { event_id: "../../other" } },
      "sensor.missing": { state: "2026-01-01T00:00:00Z", attributes: {} },
      "sensor.offline": { state: "unavailable", attributes: { event_id: "20260101000000" } },
    },
  };
  assert.equal(all(card.shadowRoot, "event-link").length, 0);
  assert.equal(find(card.shadowRoot, "site-link").attributes.href, "https://yure.fyi/");
});

test("keeps an invalid timestamp visible without making it the latest event", () => {
  const card = new registry["yure-fyi-card"]();
  card.setConfig({ entities: ["sensor.invalid", "sensor.valid"] });
  card.hass = {
    states: {
      "sensor.invalid": { state: "not-a-date", attributes: { epicenter: "Unknown time" } },
      "sensor.valid": { state: "2026-01-01T00:00:00Z", attributes: { epicenter: "Known time" } },
    },
  };
  assert.equal(find(card.shadowRoot, "place").textContent, "Known time");
  assert.match(find(all(card.shadowRoot, "row")[0], "row-detail").textContent, /not-a-date/);
  assert.equal(find(all(card.shadowRoot, "row")[0], "badge").attributes["aria-label"], "Maximum shindo: —");
});

test("distinguishes missing, unavailable and unknown sensors and updates", () => {
  const card = new registry["yure-fyi-card"]();
  card.setConfig({ entities: ["sensor.missing", "sensor.offline", "sensor.empty"] });
  card.hass = {
    states: {
      "sensor.offline": { state: "unavailable", attributes: {} },
      "sensor.empty": { state: "unknown", attributes: {} },
    },
  };
  let rows = all(card.shadowRoot, "row");
  assert.match(find(card.shadowRoot, "empty-feature").textContent, /No dated earthquake/);
  assert.match(find(rows[0], "row-detail").textContent, /Entity not found/);
  assert.match(find(rows[1], "row-detail").textContent, /Unavailable/);
  assert.match(find(rows[2], "row-detail").textContent, /No matching earthquake/);

  card.hass = {
    states: {
      "sensor.offline": {
        state: "2026-01-01T00:00:00Z",
        attributes: { max_shindo: "0", magnitude: 0, epicenter: "Test" },
      },
    },
  };
  rows = all(card.shadowRoot, "row");
  assert.equal(find(card.shadowRoot, "place").textContent, "Test");
  assert.equal(find(rows[1], "row-magnitude").textContent, "M 0");
  assert.equal(find(rows[1], "badge").attributes["aria-label"], "Maximum shindo: 0");
});
