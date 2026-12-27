const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");

class Element {
  constructor() {
    this.children = [];
    this.style = {};
    this.textContent = "";
  }
  append(child) { this.children.push(child); }
  replaceChildren(...children) { this.children = children; }
}

const registry = {};
const context = {
  HTMLElement: Element,
  document: { createElement: () => new Element() },
  customElements: { define: (name, value) => { registry[name] = value; } },
  window: {},
};
vm.runInNewContext(fs.readFileSync(path.join(__dirname, "..", "www", "yure-fyi-card.js"), "utf8"), context);

test("validates the card configuration", () => {
  const card = new registry["yure-fyi-card"]();
  assert.throws(() => card.setConfig({ entities: [] }), /at least one/);
  assert.throws(() => card.setConfig({ entities: ["light.foo"] }), /sensor/);
});

test("renders local shindo safely and distinguishes unavailable", () => {
  const card = new registry["yure-fyi-card"]();
  card.setConfig({ entities: ["sensor.tokyo", "sensor.offline"] });
  card.hass = {
    locale: { language: "en" },
    states: {
      "sensor.tokyo": {
        state: "2026-01-01T00:00:00Z",
        attributes: { friendly_name: "Tokyo", observed_shindo: "5_lower", max_shindo: "6_upper", magnitude: 5, epicenter: "<b>Bay</b>" },
      },
      "sensor.offline": { state: "unavailable", attributes: {} },
    },
  };
  assert.equal(card.children[0].header, "Yure FYI");
  assert.equal(context.window.customCards[0].type, "yure-fyi-card");
  assert.equal(context.window.customCards[0].name, "Yure FYI");
  const sections = card.children[0].children[0].children;
  assert.match(sections[0].children[1].textContent, /Observed shindo 5-/);
  assert.match(sections[0].children[1].textContent, /<b>Bay<\/b>/);
  assert.match(sections[1].children[1].textContent, /Unavailable/);
});
