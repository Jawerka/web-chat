import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

const template = readFileSync(new URL('../../templates/chat.html', import.meta.url), 'utf8');

test('settings navigation is grouped by scope and follows its section order', () => {
  const nav = template.match(/<nav class="settings-nav"[\s\S]*?<\/nav>/)?.[0];
  assert.ok(nav);
  assert.match(nav, /Этот браузер/);
  assert.match(nav, /Сервер и аккаунт/);
  const navTargets = [...nav.matchAll(/data-settings-target="([^"]+)"/g)].map((match) => match[1]);
  const contentStart = template.indexOf('<div class="settings-content');
  const sectionTargets = [
    'settings-conversation',
    'settings-llm',
    'settings-sd',
    'settings-interface',
    'settings-account-section',
    'settings-admin-section',
    'settings-presets',
  ];
  const contentOrder = sectionTargets
    .map((target) => template.indexOf(`id="${target}"`, contentStart))
    .filter((position) => position >= 0);
  assert.deepEqual(navTargets, sectionTargets);
  assert.deepEqual(contentOrder, [...contentOrder].sort((a, b) => a - b));
  assert.match(template, /сохраняются только в этом браузере/);
  assert.match(template, /Глобальные инструкции на сервере/);
});
