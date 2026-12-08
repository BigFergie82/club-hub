const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '../clubhub/static/theme.js'), 'utf8');

function browser({ saved, dark = false, blocked = false, storage = new Map() } = {}) {
  if (saved !== undefined) storage.set('clubhub-theme', saved);
  const listeners = new Map();
  let onSystemChange;
  const root = { dataset: {}, offsetHeight: 0, classList: { add() {}, remove() {} } };
  const system = {
    matches: dark,
    addEventListener(type, callback) { onSystemChange = callback; },
  };
  const window = {
    matchMedia: () => system,
    requestAnimationFrame: (callback) => callback(),
    localStorage: {
      getItem(key) { if (blocked) throw new Error('Storage blocked'); return storage.get(key) ?? null; },
      setItem(key, value) { if (blocked) throw new Error('Storage blocked'); storage.set(key, value); },
    },
    addEventListener(type, callback) {
      if (!listeners.has(type)) listeners.set(type, []);
      listeners.get(type).push(callback);
    },
    dispatchEvent(event) { for (const callback of listeners.get(event.type) ?? []) callback(event); },
  };
  vm.runInNewContext(source, { window, document: { documentElement: root }, Event: class {
    constructor(type) { this.type = type; }
  } });
  return {
    theme: window.ClubHubTheme,
    mode: () => root.dataset.theme,
    storage,
    systemChange(dark) { system.matches = dark; onSystemChange(); },
    storageChange(value) { window.dispatchEvent({ type: 'storage', key: 'clubhub-theme', newValue: value }); },
    pageshow() { window.dispatchEvent({ type: 'pageshow' }); },
  };
}

test('System follows the device until an explicit theme is selected', () => {
  const page = browser();
  assert.equal(page.theme.getPreference(), 'system');
  assert.equal(page.mode(), 'light');
  page.systemChange(true);
  assert.equal(page.mode(), 'dark');
  page.theme.setPreference('light');
  page.systemChange(true);
  assert.equal(page.mode(), 'light');
  page.theme.setPreference('system');
  assert.equal(page.mode(), 'dark');
});

test('A saved choice is applied during initialization and survives navigation', () => {
  const page = browser({ dark: false });
  page.theme.setPreference('dark');
  assert.equal(page.storage.get('clubhub-theme'), 'dark');
  const next = browser({ storage: page.storage, dark: false });
  assert.equal(next.mode(), 'dark');
  assert.equal(next.theme.getPreference(), 'dark');
});

test('Choices from another tab and browser-cache restores stay synchronized', () => {
  const page = browser({ saved: 'light' });
  page.storage.set('clubhub-theme', 'dark');
  page.storageChange('dark');
  assert.equal(page.mode(), 'dark');
  assert.equal(page.theme.getPreference(), 'dark');
  page.storage.set('clubhub-theme', 'light');
  page.pageshow();
  assert.equal(page.mode(), 'light');
  page.storageChange(null);
  assert.equal(page.theme.getPreference(), 'system');
});

test('Blocked storage does not break switching or the current choice', () => {
  const page = browser({ blocked: true, dark: false });
  assert.equal(page.mode(), 'light');
  assert.doesNotThrow(() => page.theme.setPreference('dark'));
  page.pageshow();
  assert.equal(page.mode(), 'dark');
  page.theme.setPreference('system');
  assert.equal(page.mode(), 'light');
});

test('Unsupported stored values fall back to System', () => {
  const page = browser({ saved: 'invalid', dark: true });
  assert.equal(page.theme.getPreference(), 'system');
  assert.equal(page.mode(), 'dark');
  page.theme.setPreference('other');
  assert.equal(page.theme.getPreference(), 'system');
});
