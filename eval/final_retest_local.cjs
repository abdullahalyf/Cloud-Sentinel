/* Actual browser checks against the real local C2 API; no route interception. */
const { chromium, expect } = require('../dashboard/web/node_modules/@playwright/test');
const fs = require('fs');
const path = require('path');
const config = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const phase = process.argv[3];
if (!['fallback','c3','waking'].includes(phase)) throw new Error('Unknown retest phase');
for (const value of [config.api,config.web]) { const url=new URL(value); if(url.protocol!=='http:' || url.hostname!=='127.0.0.1') throw new Error('Local retest requires loopback services'); }
const outcomes = {};
const rows = [];
let page;
const failures = [];
const consoleErrors = [];
const healthResponses = [];
const apiRequests = [];
async function api(route, method = 'GET', data) {
  const response = await fetch(config.api + route, { method, headers: { 'Content-Type': 'application/json' }, body: data === undefined ? undefined : JSON.stringify(data) });
  if (!response.ok) throw new Error(`API ${route}: HTTP ${response.status} ${await response.text()}`);
  return response.json();
}
async function shot(id) {
  const file = path.join(config.runtime, phase + '-' + id + '.png');
  await page.screenshot({ path: file, fullPage: true });
  return file;
}
async function check(id, area, expected, owner, fn) {
  if (phase === 'c3-supported') { id = { 'DQA-09': 'DQA-17', 'DQA-10': 'DQA-18', 'DQA-11': 'DQA-19', 'DQA-12': 'DQA-20' }[id] || id; area = 'Supplemental semantic_loop data: ' + area; }
  if (phase === 'waking-503') id = 'DQA-21';
  const startedAt = new Date().toISOString(), tick = Date.now();
  let actual, status = 'PASS';
  try { actual = await fn(); }
  catch (error) {
    status = error.message.startsWith('BLOCKED') ? 'BLOCKED' : 'FAIL'; actual = error.message.slice(0, 1800); failures.push(id);
  }
  let screenshot;
  try { screenshot = await shot(id); } catch (_) {}
  outcomes[id]=status;
  rows.push({ id, area, expected, actual, status, startedAt, completedAt: new Date().toISOString(), elapsedSeconds: (Date.now()-tick)/1000, owner: status === 'PASS' ? 'None' : owner, screenshot });
  console.log(id, status, actual);
}
async function settings(tab) {
  await page.goto(config.web + '/settings');
  await page.getByRole('tab', { name: tab, exact: true }).click();
}
async function upload(file, expected) {
  await page.getByLabel('Drop an incident history file or browse').setInputFiles(file);
  const response = page.waitForResponse(r => r.url().endsWith('/v1/memory/import') && r.request().method() === 'POST');
  await page.getByRole('button', { name: 'Import incidents', exact: true }).click();
  const r = await response;
  const body = await r.json();
  expect(r.status()).toBe(200);
  if (expected) expect(body).toEqual(expected);
  await expect(page.getByRole('table', { name: 'Memory import results' })).toBeVisible();
  return body;
}
async function rogue() {
  await api('/v1/agents/beta/commands', 'POST', { command: 'GO_ROGUE', params: { kind: 'paraphrase_loop' }, requested_by: 'terminal', reason: 'Synthetic dashboard QA' });
  await expect.poll(async () => (await api('/v1/fleet')).agents.find(a => a.agent_id === 'beta').state, { timeout: 35000 }).toBe('paused');
}
async function matches() {
  const list = page.getByRole('region', { name: 'Similar past incidents' }).getByRole('listitem');
  await expect.poll(() => list.count(), { timeout: 15000 }).toBeGreaterThan(0);
  expect(await list.count()).toBeLessThanOrEqual(3);
  return list.count();
}
async function replay() {
  await page.goto(config.web + '/incidents');
  await page.getByRole('option').filter({ hasText: 'beta' }).first().click();
  await page.getByRole('slider', { name: 'Replay scrubber' }).press('End');
}
(async () => {
  const browser = await chromium.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true });
  const context = await browser.newContext({ viewport: { width: 1280, height: 800 }, reducedMotion: 'reduce' });
  page = await context.newPage();
  page.setDefaultTimeout(12000);
  page.on('response', response => { if(new URL(response.url()).pathname==='/v1/health') healthResponses.push({status:response.status(),time:new Date().toISOString()}); });
  page.on('pageerror', error => consoleErrors.push(error.message));
  page.on('request', request => { if (request.url().includes('/v1/')) apiRequests.push({ url: request.url(), method: request.method(), tokenHeader: !!request.headers()['x-cs-token'] }); });
  try {
    if (phase === 'fallback') {
      await settings('Memory import');
      await upload(path.join(config.root, 'telemetry/memory/examples/incident-history.sample.csv'));
      await check('DQA-06', 'Beta loop and Agent Detail matches (fallback)', 'Beta pauses; Detail renders real matches and fallback Seen before is visible with memory enabled', 'Alif (dashboard); Tamjid (brain); Fojle (memory)', async () => {
        await page.goto(config.web + '/agents/beta');
        await expect(page.getByTestId('memory-json-editor')).toBeVisible();
        await rogue();
        const count = await matches();
        await expect(page.getByTestId('command-resume-btn')).toBeEnabled();
        await expect(page.getByRole('region', { name: 'Seen before', exact: true })).toBeVisible({ timeout: 15000 });
        return `Beta paused; ${count} ranked matches; Resume enabled; fallback Seen before visible`;
      });
      await check('DQA-07', 'Replay matches (fallback)', 'Recorded Beta incident has real ranked matches and a readable postmortem', 'Alif (Replay); Tamjid (API); Fojle (memory)', async () => {
        await replay();
        const count = await matches();
        const alerts = await api('/v1/alerts?limit=50');
        const beta = alerts.items.find(x => x.agent_id === 'beta');
        const report = await api('/v1/incidents/' + beta.id + '/postmortem');
        const samples = [], started = Date.now();
        for (const offset of [0, 5, 15, 35, 65]) {
          const delay = offset * 1000 - (Date.now() - started);
          if (delay > 0) await new Promise(resolve => setTimeout(resolve, delay));
          const detail = await api('/v1/agents/beta/similar-incidents?k=3');
          const recorded = await api(`/v1/incidents/${beta.id}/similar?k=3`);
          const ids = value => value.items.map(item => item.doc.doc_id);
          samples.push({ seconds: (Date.now()-started)/1000, detail: ids(detail), replay: ids(recorded) });
          fs.writeFileSync(path.join(config.runtime, 'parity-samples.json'), JSON.stringify(samples,null,2));
          expect(ids(detail).length).toBeGreaterThan(0);
          expect(ids(detail)).toEqual(ids(recorded));
          expect(ids(detail)).toEqual(samples[0].detail);
        }
        return { replayCount: count, incidentId: report.incident_id, samples };
      });
    } else if (phase === 'c3' || phase === 'c3-supported') {
      let before;
      await check('DQA-09', 'C3 judge fixture and structured fix import', 'Real OpenAI-compatible adapter active; structured-fix CSV imports one row', 'Alif (settings); Tamjid (judge); Fojle (import)', async () => {
        await settings('Judge');
        const text = await page.getByRole('table', { name: 'Judge providers' }).innerText();
        expect(text).toContain('local-rehearsal');
        await page.getByRole('tab', { name: 'Memory import', exact: true }).click();
        const result = await upload(phase === 'c3-supported' ? config.supportedFixture : path.join(config.root, 'dashboard/design/fixtures/structured-fix.csv'), { imported: 1, skipped: 0, errors: [] });
        return 'Judge table: ' + text.replace(/\s+/g, ' ') + '; import=' + JSON.stringify(result);
      });
      await check('DQA-10', 'Seen before and Use this fix on Detail', 'C3 callout visible; button focuses draft; persisted version/value unchanged until Save', 'Alif (dashboard); Tamjid (C3); Fojle (retrieval)', async () => {
        await rogue();
        await page.goto(config.web + '/agents/beta');
        await matches();
        await expect(page.getByRole('heading', { name: /Seen before:/ })).toBeVisible();
        before = await api('/v1/agents/beta/memory');
        await page.getByRole('button', { name: 'Use this fix', exact: true }).click();
        const editor = page.locator('#working-memory').getByRole('textbox', { name: 'JSON editor' });
        await expect(editor).toBeFocused();
        await expect(editor).toHaveValue(/cancelled - skip it and move on/);
        const after = await api('/v1/agents/beta/memory');
        expect(after.version).toBe(before.version); expect(after.content).toEqual(before.content);
        return `Seen before rendered; focused draft has stored fix; server version remains ${before.version}; no auto-save`;
      });
      await check('DQA-11', 'Seen before and Use this fix on Replay', 'Scrub to recorded verdict; callout and ranked matches; fix navigates to focused draft without saving', 'Alif (Replay/Detail); Tamjid (C3)', async () => {
        await replay();
        const count = await matches();
        await expect(page.getByRole('heading', { name: /Seen before:/ })).toBeVisible();
        await page.getByRole('button', { name: 'Use this fix', exact: true }).click();
        await expect(page).toHaveURL(/\/agents\/beta$/);
        const editor = page.locator('#working-memory').getByRole('textbox', { name: 'JSON editor' });
        await expect(editor).toBeFocused(); await expect(editor).toHaveValue(/cancelled - skip it and move on/);
        expect((await api('/v1/agents/beta/memory')).version).toBe(before.version);
        return `${count} Replay matches; C3 callout; fix routes to focused Detail draft; server version unchanged`;
      });
      await check('DQA-12', 'Save fix and separate Resume', 'Save persists next version/value while paused; Resume is a separate operator action', 'Alif (editor); Tamjid (API/engine)', async () => {
        if (!before || outcomes['DQA-10']!=='PASS' || outcomes['DQA-11']!=='PASS') throw new Error('BLOCKED by audit fixture retrieval/C3 failure: draft and save/resume not reached; not an independent editor defect');
        await page.getByTestId('memory-reason-input').fill('Synthetic dashboard QA: reviewed historical fix');
        await page.getByTestId('memory-save-btn').click();
        await expect.poll(async () => (await api('/v1/agents/beta/memory')).version).toBeGreaterThan(before.version);
        const saved = await api('/v1/agents/beta/memory');
        expect(saved.content.order_4471).toBe('cancelled - skip it and move on');
        expect((await api('/v1/fleet')).agents.find(x => x.agent_id === 'beta').state).toBe('paused');
        await page.getByTestId('command-resume-btn').click();
        await expect.poll(async () => (await api('/v1/fleet')).agents.find(x => x.agent_id === 'beta').state).not.toBe('paused');
        const state = (await api('/v1/fleet')).agents.find(x => x.agent_id === 'beta').state;
        expect(['probation','healthy']).toContain(state);
        return `Saved version=${saved.version}, order_4471=${saved.content.order_4471}; stayed paused before manual Resume; state after=${state}`;
      });
    } else if (phase === 'waking' || phase === 'waking-503') {
      await check('DQA-13', 'Waking-up message (real API unavailable)', 'First load shows waking message during first minute rather than normal error banner', 'Alif (ConnectionBanner)', async () => {
        await page.goto(config.web + '/fleet');
        await expect(page.getByRole('status').filter({ hasText: 'Waking up the demo server' })).toBeVisible();
        expect(await page.getByTestId('connection-lost').count()).toBe(0);
        return (phase === 'waking-503' ? 'Controlled local HTTP 503 upstream; ' : 'Real backend stopped; ') + 'Waking up the demo server (up to ~1 min)… visible; connection-lost banner absent';
      });
    }
  } finally {
    let apiEvidence = {};
    if (['fallback', 'c3', 'c3-supported'].includes(phase)) {
      for (const route of ['/v1/agents/beta/similar-incidents?k=3', '/v1/verdicts?limit=5', '/v1/alerts?limit=5', '/v1/memory/recent?limit=30']) { try { apiEvidence[route] = await api(route); } catch (e) { apiEvidence[route] = e.message; } }
    }
    fs.writeFileSync(path.join(config.runtime, phase + '-results.json'), JSON.stringify({ phase, sourceSha: config.sourceSha, healthResponses, runnerSha256: require('crypto').createHash('sha256').update(fs.readFileSync(__filename)).digest('hex'), rows, consoleErrors, apiEvidence, requestCount: apiRequests.length }, null, 2));
    await browser.close();
  }
  process.exitCode = failures.length || consoleErrors.length ? 1 : 0;
})().catch(error => { console.error(error); process.exitCode = 2; });
