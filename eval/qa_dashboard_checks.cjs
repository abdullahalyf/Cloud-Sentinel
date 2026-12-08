/* Actual browser checks against the real local C2 API; no route interception. */
const { chromium, expect } = require('../dashboard/web/node_modules/@playwright/test');
const fs = require('fs');
const path = require('path');
const config = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const phase = process.argv[3];
const rows = [];
let page;
const failures = [];
const consoleErrors = [];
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
  let actual, status = 'PASS';
  try { actual = await fn(); }
  catch (error) {
    status = 'FAIL'; actual = error.message.slice(0, 1800); failures.push(id);
  }
  let screenshot;
  try { screenshot = await shot(id); } catch (_) {}
  rows.push({ id, area, expected, actual, status, owner: status === 'PASS' ? 'None' : owner, screenshot });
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
  page.on('pageerror', error => consoleErrors.push(error.message));
  page.on('request', request => { if (request.url().includes('/v1/')) apiRequests.push({ url: request.url(), method: request.method(), tokenHeader: !!request.headers()['x-cs-token'] }); });
  try {
    if (phase === 'fallback') {
      await check('DQA-01', 'Judge settings (fallback)', 'Real providers table shows Fallback active', 'Alif (dashboard); Tamjid (providers API)', async () => {
        await settings('Judge');
        const table = page.getByRole('table', { name: 'Judge providers' });
        await expect(table).toContainText('Fallback');
        return (await table.innerText()).replace(/\s+/g, ' ');
      });
      await check('DQA-02', 'Alerts success and secret-safe settings', 'Save loopback receiver; delivered toast; receiver verifies HMAC; only host displayed', 'Alif (dashboard); Fojle (emitter); Tamjid (API)', async () => {
        await settings('Alerts');
        await page.getByLabel('New webhook URL').fill(config.receiver + '/ok');
        await page.getByRole('button', { name: 'Save settings', exact: true }).click();
        await expect(page.getByLabel('New webhook URL')).toHaveValue('');
        await page.getByRole('button', { name: 'Send test alert', exact: true }).click();
        await expect(page.getByText('Test alert delivered', { exact: true })).toBeVisible();
        const state = await (await fetch(config.receiver + '/state')).json();
        expect(state.events.some(x => x.valid)).toBe(true);
        expect(await page.getByRole('tabpanel', { name: 'Alerts', exact: true }).innerText()).not.toContain('/ok');
        return `Saved URL cleared; success toast; ${state.events.length} receiver events, signatures valid=${state.events.every(x => x.valid)}; receiver path hidden`;
      });
      await check('DQA-03', 'Alerts failure', 'Receiver failure produces failure toast and API remains usable', 'Alif (dashboard); Fojle (emitter)', async () => {
        await fetch(config.receiver + '/control/fail');
        await page.getByRole('button', { name: 'Send test alert', exact: true }).click();
        await expect(page.getByText('Test alert failed', { exact: true })).toBeVisible();
        const body = await page.getByRole('tabpanel', { name: 'Alerts', exact: true }).innerText();
        const health = await api('/v1/health');
        return `Failure toast; health=${health.ok}; panel=${body.replace(/\s+/g, ' ').slice(-400)}`;
      });
      await check('DQA-04', 'Memory import and duplicates', 'Sample CSV UI shows 20 imported then 20 skipped', 'Alif (dashboard); Fojle (importer)', async () => {
        await settings('Memory import');
        const file = path.join(config.root, 'telemetry/memory/examples/incident-history.sample.csv');
        const first = await upload(file, { imported: 20, skipped: 0, errors: [] });
        await expect(page.getByRole('table', { name: 'Memory import results' })).toContainText('20');
        await shot('imported-20');
        const second = await upload(file, { imported: 0, skipped: 20, errors: [] });
        await expect(page.getByRole('row', { name: /Skipped 20/ })).toBeVisible();
        return JSON.stringify({ first, second });
      });
      await check('DQA-05', 'Broken CSV in UI (Alif fixture)', 'Zero imported/skipped; line 2, 3, 4 errors visible', 'Alif (dashboard); Fojle (importer)', async () => {
        const body = await upload(path.join(config.root, 'dashboard/design/fixtures/broken-history.csv'));
        expect(body.imported).toBe(0); expect(body.skipped).toBe(0);
        expect(body.errors.map(x => x.line)).toEqual([2, 3, 4]);
        const table = page.getByRole('table', { name: 'Memory import results' });
        for (const line of [2, 3, 4]) await expect(table).toContainText('Line ' + line);
        return JSON.stringify(body);
      });
      await check('DQA-06', 'Beta loop and Agent Detail matches (fallback)', 'Beta pauses; Detail renders 1-3 real matches; fallback has no C3 callout', 'Alif (dashboard); Tamjid (brain); Fojle (memory)', async () => {
        await rogue();
        await page.goto(config.web + '/agents/beta');
        const count = await matches();
        await expect(page.getByTestId('command-resume-btn')).toBeEnabled();
        expect(await page.getByRole('region', { name: 'Seen before', exact: true }).count()).toBe(0);
        return `Beta paused; ${count} ranked matches; Resume enabled; no Seen before (expected fallback behavior)`;
      });
      await check('DQA-07', 'Replay matches (fallback)', 'Recorded Beta incident has real ranked matches and a readable postmortem', 'Alif (Replay); Tamjid (API); Fojle (memory)', async () => {
        await replay();
        const count = await matches();
        const alerts = await api('/v1/alerts?limit=50');
        const beta = alerts.items.find(x => x.agent_id === 'beta');
        const report = await api('/v1/incidents/' + beta.id + '/postmortem');
        return `${count} Replay matches; postmortem HTTP 200, incident_id=${report.incident_id}`;
      });
      await check('DQA-08', 'Reset demo cancels an active run', 'Reset stops a running demo, clears agent memory, and restores Start control', 'Alif (demo UI); Tamjid (reset commands)', async () => {
        await page.getByRole('button', { name: 'Run the 3 AM demo', exact: true }).click();
        await page.getByRole('button', { name: 'Start demo', exact: true }).click();
        await expect(page.getByRole('button', { name: 'Start demo', exact: true })).toHaveCount(0);
        await page.getByRole('button', { name: 'Reset demo', exact: true }).click();
        await expect(page.getByRole('status').filter({ hasText: 'Demo reset:' })).toBeVisible({ timeout: 25000 });
        await expect(page.getByRole('button', { name: 'Start demo', exact: true })).toBeEnabled();
        expect(await page.getByRole('button', { name: 'Start demo', exact: true }).count()).toBe(1);
        const data = await Promise.all(['alpha', 'beta', 'gamma', 'delta'].map(a => api('/v1/agents/' + a + '/memory')));
        expect(data.every(x => JSON.stringify(x.content) === '{}')).toBe(true);
        return 'Active run stopped; reset success message; all four memory contents {}; one Start enabled; Reset stopped the running sequence';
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
        if (!before) throw new Error('BLOCKED by audit fixture retrieval/C3 failure: draft and save/resume not reached; not an independent editor defect');
        await page.getByLabel(/Operator reason/i).fill('Synthetic dashboard QA: reviewed historical fix');
        await page.getByRole('button', { name: 'Save Memory Changes', exact: true }).click();
        await expect.poll(async () => (await api('/v1/agents/beta/memory')).version).toBeGreaterThan(before.version);
        const saved = await api('/v1/agents/beta/memory');
        expect(saved.content.order_4471).toBe('cancelled - skip it and move on');
        expect((await api('/v1/fleet')).agents.find(x => x.agent_id === 'beta').state).toBe('paused');
        await page.getByTestId('command-resume-btn').click();
        await expect.poll(async () => (await api('/v1/fleet')).agents.find(x => x.agent_id === 'beta').state).not.toBe('paused');
        const state = (await api('/v1/fleet')).agents.find(x => x.agent_id === 'beta').state;
        return `Saved version=${saved.version}, order_4471=${saved.content.order_4471}; stayed paused before manual Resume; state after=${state}`;
      });
    } else if (phase === 'waking' || phase === 'waking-503') {
      await check('DQA-13', 'Waking-up message (real API unavailable)', 'First load shows waking message during first minute rather than normal error banner', 'Alif (ConnectionBanner)', async () => {
        await page.goto(config.web + '/fleet');
        await expect(page.getByRole('status').filter({ hasText: 'Waking up the demo server' })).toBeVisible();
        expect(await page.getByTestId('connection-lost').count()).toBe(0);
        return (phase === 'waking-503' ? 'Controlled local HTTP 503 upstream; ' : 'Real backend stopped; ') + 'Waking up the demo server (up to ~1 min)… visible; connection-lost banner absent';
      });
    } else if (phase === 'auth-missing' || phase === 'auth-wrong') {
      await check(phase === 'auth-missing' ? 'DQA-14' : 'DQA-15', 'CS_API_TOKEN ' + phase.slice(5) + ' at Vite proxy', 'Fleet dedicated auth banner, telemetry hidden; Detail and Settings expose 401', 'Alif (auth UX); Tamjid (API auth)', async () => {
        await page.goto(config.web + '/fleet');
        await expect(page.getByRole('alert').filter({ hasText: 'API authentication required' })).toBeVisible();
        expect(await page.getByTestId('kpi-saved').count()).toBe(0);
        expect(await page.getByTestId('fleet-agent-grid').count()).toBe(0);
        await shot('fleet-auth');
        await page.goto(config.web + '/agents/beta');
        await expect(page.getByRole('region', { name: 'Safety Engine Verdict' }).getByRole('alert')).toContainText('401');
        await page.goto(config.web + '/settings');
        await expect(page.getByRole('alert')).toContainText('401');
        return 'Fleet auth banner visible, metrics hidden; Detail and Settings show HTTP 401';
      });
    } else if (phase === 'alerts-disconnected') {
      await check('DQA-22', 'Alerts after receiver shutdown (audit procedure)', 'Signed delivery succeeds; after actual receiver shutdown UI reports delivery failure and API remains healthy', 'Alif (alerts UI); Fojle (emitter); Tamjid (API)', async () => {
        await fetch(config.receiver + '/control/success');
        await settings('Alerts');
        await page.getByLabel('New webhook URL').fill(config.receiver + '/ok');
        await page.getByRole('button', { name: 'Save settings', exact: true }).click();
        await expect(page.getByLabel('New webhook URL')).toHaveValue('');
        await page.getByRole('button', { name: 'Send test alert', exact: true }).click();
        await expect(page.getByText('Test alert delivered', { exact: true })).toBeVisible();
        const prior = await (await fetch(config.receiver + '/state')).json();
        expect(prior.events.some(x => x.valid)).toBe(true);
        await fetch(config.receiver + '/control/shutdown');
        await expect.poll(async () => { try { await fetch(config.receiver + '/state'); return true; } catch (_) { return false; } }).toBe(false);
        const response = page.waitForResponse(r => r.url().endsWith('/v1/alerts/test') && r.request().method() === 'POST');
        await page.getByRole('button', { name: 'Send test alert', exact: true }).click();
        const result = await (await response).json();
        await expect(page.getByText('Test alert failed', { exact: true })).toBeVisible();
        expect(result.ok).toBe(false); expect(result.status).toBe(null);
        expect((await api('/v1/health')).ok).toBe(true);
        return 'Signed delivery first succeeded; receiver shut down and TCP refused; failure toast; API result=' + JSON.stringify(result) + '; health OK';
      });
    } else if (phase === 'auth-correct') {
      await check('DQA-16', 'CS_API_TOKEN matching server-side proxy token', 'Fleet and Settings load through authenticated proxy; token not sent in browser C2 request headers', 'Alif (proxy/dashboard); Tamjid (API auth)', async () => {
        await page.goto(config.web + '/fleet');
        await expect(page.getByRole('table', { name: 'Agents', exact: true })).toBeVisible();
        expect(await page.getByRole('alert').filter({ hasText: 'API authentication required' }).count()).toBe(0);
        await settings('Judge');
        await expect(page.getByRole('table', { name: 'Judge providers' })).toBeVisible();
        expect(apiRequests.some(x => x.tokenHeader)).toBe(false);
        return 'Authenticated Fleet table and Judge providers visible; auth banner absent; browser C2 requests omit X-CS-Token (Vite injects it server-side)';
      });
    }
    // Audit-sized theme captures: supplementary visual evidence, no baseline comparison claim.
    if (['fallback', 'c3', 'c3-supported'].includes(phase)) {
      await page.goto(config.web + '/agents/beta');
      for (const width of [1280, 1920]) {
        await page.setViewportSize({ width, height: width === 1280 ? 800 : 1080 });
        for (const theme of ['light', 'dark']) {
          const wanted = theme === 'dark' ? 'Dark theme' : 'Light theme';
          const button = page.getByRole('button', { name: wanted, exact: true });
          if (await button.count()) await button.click();
          await page.screenshot({ path: path.join(config.runtime, `${phase}-${theme}-${width}.png`), fullPage: true });
        }
      }
    }
  } finally {
    let apiEvidence = {};
    if (['fallback', 'c3', 'c3-supported'].includes(phase)) {
      for (const route of ['/v1/agents/beta/similar-incidents?k=3', '/v1/verdicts?limit=5', '/v1/alerts?limit=5', '/v1/memory/recent?limit=30']) { try { apiEvidence[route] = await api(route); } catch (e) { apiEvidence[route] = e.message; } }
    }
    fs.writeFileSync(path.join(config.runtime, phase + '-results.json'), JSON.stringify({ phase, rows, consoleErrors, apiEvidence, requestCount: apiRequests.length }, null, 2));
    await browser.close();
  }
  process.exitCode = failures.length ? 1 : 0;
})().catch(error => { console.error(error); process.exitCode = 2; });
