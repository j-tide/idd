// Execute the production bootstrap with controllable media, storage and native HTTP signals.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const script = fs.readFileSync(0, "utf8");

function openPage({native = "", browserDark = false, storage = new Map(), key = "idd_board_theme"} = {}) {
  const media = new EventTarget();
  media.matches = browserDark;
  const document = new EventTarget();
  document.documentElement = {lang: "zh-CN", dataset: {}, style: {}};
  document.currentScript = {dataset: {preferenceKey: key, systemTheme: native}};
  const button = new EventTarget();
  const label = {};
  const shape = {setAttribute(name, value) { this[name] = value; }};
  button.querySelector = selector => selector === "path" ? shape : label;
  button.setAttribute = (name, value) => { button[name] = value; };
  const connections = [];
  class EventSource {
    constructor(url) { assert.equal(url, "/api/appearance"); connections.push(this); }
    close() { this.closed = true; }
    send(theme) { this.onmessage({data: theme}); }
  }
  const context = {
    document, EventSource, window: new EventTarget(),
    localStorage: {
      getItem: name => storage.get(name) ?? null,
      setItem: (name, value) => storage.set(name, value),
      removeItem: name => storage.delete(name),
    },
    matchMedia: query => query.includes("color-scheme") ? media : {matches: true},
  };
  const appearance = vm.runInNewContext(script + "\niddAppearance", context);
  const render = appearance.bind(button);
  return {document, root: document.documentElement, media, button, label, connections, render,
          click() { button.dispatchEvent(new Event("click")); }};
}

function check() {
  const storage = new Map();
  const page = openPage({browserDark: true, native: "light", storage});
  assert.equal(page.root.dataset.theme, "light");
  assert.equal(page.label.textContent, "跟随系统");
  assert.equal(storage.size, 0);
  const initialStream = page.connections[0];
  initialStream.send("dark");
  assert.equal(page.root.dataset.theme, "dark");
  page.click();
  assert.equal(page.root.dataset.theme, "light");
  assert.equal(initialStream.closed, true);
  initialStream.send("dark");
  assert.equal(page.root.dataset.theme, "light");
  page.click();
  assert.equal(openPage({native: "light", storage}).root.dataset.theme, "dark");
  page.root.lang = "en";
  page.render();
  assert.equal(page.label.textContent, "Dark");
  assert.match(page.button["aria-label"], /Dark.+Follow system/);
  page.click();
  assert.equal(page.label.textContent, "Follow system");
  assert.equal(page.connections.length, 2);
  page.document.hidden = true;
  page.document.dispatchEvent(new Event("visibilitychange"));
  assert.equal(page.connections[1].closed, true);
  page.document.hidden = false;
  page.document.dispatchEvent(new Event("visibilitychange"));
  assert.equal(page.connections.length, 3);

  const remote = openPage();
  assert.equal(remote.root.dataset.theme, "light");
  assert.equal(remote.connections.length, 0);
  remote.media.matches = true;
  remote.media.dispatchEvent(new Event("change"));
  assert.equal(remote.root.dataset.theme, "dark");
  assert.equal(remote.connections.length, 0);
  remote.click();
  remote.media.dispatchEvent(new Event("change"));
  assert.equal(remote.root.dataset.theme, "light");
}
check();
