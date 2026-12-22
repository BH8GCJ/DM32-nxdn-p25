// SPDX-License-Identifier: MIT
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { runInNewContext } from 'node:vm';

const read = path => readFileSync(new URL('../' + path, import.meta.url));

test('home download, manifest and flasher agree', () => {
  const page = read('index.html').toString();
  const { releases } = JSON.parse(read('data/releases.json'));
  const full = releases.find(r => r.variant === 'full');
  for (const value of [full.version, full.image, full.manifest, full.sha256, `${full.size} B`])
    assert.ok(page.includes(value), value);
  for (const r of releases) {
    const manifest = JSON.parse(read(r.manifest));
    assert.equal(manifest.image.sha256, r.sha256);
    assert.equal(manifest.version, full.version);
    assert.equal(createHash('sha256').update(read(r.image)).digest('hex'), r.sha256);
  }
});

test('release offers merged standard and satellite packages with their original formats', () => {
  const { releases } = JSON.parse(read('data/releases.json'));
  assert.deepEqual(releases.map(r => r.variant).sort(), ['full', 'satellite']);
  const strings = JSON.parse(read('flash/index.html').toString().match(/id="i18n">(.*?)<\/script>/s)[1]);
  for (const r of releases) {
    assert.ok(strings[`flash.preset.${r.variant}`]);
    const manifest = JSON.parse(read(r.manifest));
    assert.equal(manifest.format, 'rfoundry-release/1');
    assert.equal(manifest.codec.included, false);
    const features = new Set(r.features.split(','));
    for (const feature of ['MONITOR_SCAN', 'CW', 'POCSAG_TX']) assert.ok(features.has(feature), feature);
    assert.equal(features.has('SATELLITE_TLE'), r.variant === 'satellite');
    assert.equal(features.has('M17'), r.variant === 'full');
    assert.equal(features.has('DSTAR'), r.variant === 'full');
    assert.ok(!r.image.includes('experimental'));
  }
});

test('tone feedback has Chinese labels and substitutions', () => {
  const html = read('codeplug/index.html').toString();
  const strings = JSON.parse(html.match(/id="i18n">(.*?)<\/script>/s)[1]);
  assert.ok(strings['editor.sig.saved']);
  for (const key of ['ms', 'max']) assert.ok(strings['editor.sig.over'].includes(`{${key}}`));
});

test('offline cache only includes shipped files and never substitutes another manifest', async () => {
  const events = {};
  const self = { registration: { scope: 'https://example.org/flasher/' }, addEventListener: (name, handler) => events[name] = handler, skipWaiting() {} };
  const store = { addAll: entries => entries.forEach(entry => read(entry.split('?')[0])), match: async () => undefined };
  runInNewContext(read('sw.js').toString(), { self, caches: { open: async () => store }, location: { origin: 'https://example.org' }, URL, Response, fetch: async () => { throw Error('offline'); } });
  let pending;
  events.install({ waitUntil: p => pending = p });
  await pending;
  events.fetch({ request: { method: 'GET', url: self.registration.scope + 'firmware/dm32/missing.json' }, respondWith: p => pending = p });
  assert.equal((await pending).type, 'error');
});
