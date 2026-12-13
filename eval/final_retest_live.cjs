/* Final retest derived from OR-5: explicitly authorized synthetic live demo; no route mocks or deployment. */
const fs = require('fs');
const path = require('path');
const { createRequire } = require('module');
const args = process.argv.slice(2);
const option = (name, fallback) => args.includes(name) ? args[args.indexOf(name) + 1] : fallback;
if (!args.includes('--run-live-demo')) throw new Error('Use --run-live-demo only with explicit permission to operate the synthetic live demo.');
const origin = option('--url', 'https://cloudsentinel-sigma.vercel.app');
if (origin !== 'https://cloudsentinel-sigma.vercel.app') throw new Error('This audit is scoped to the requested synthetic live demo.');
const moduleRoot = path.resolve(option('--playwright-root', 'dashboard/web'));
const { chromium, expect } = createRequire(path.join(moduleRoot, 'package.json'))('@playwright/test');
const output = path.resolve(option('--output', 'eval/evidence/live-or5'));
fs.mkdirSync(output, { recursive: true });
const result = { url: origin, localSourceSha: require('child_process').execFileSync('git', ['rev-parse', 'HEAD'], { encoding: 'utf8' }).trim(), deployedGitSha: 'not exposed/verified', runnerSha256: require('crypto').createHash('sha256').update(fs.readFileSync(__filename)).digest('hex'), startedAt: new Date().toISOString(), timezone: 'Asia/Dhaka', rows: [], commands: [], errors: [] };
async function openDemo(page) {
  let buttons = page.getByRole('button', { name: 'Run the 3 AM demo', exact: true });
  if (!(await buttons.count())) {
    const navigation = page.getByRole('button', { name: 'Open navigation', exact: true });
    if (await navigation.isVisible()) await navigation.click();
  }
  await buttons.first().click();
}
const save = () => fs.writeFileSync(path.join(output, 'results.json'), JSON.stringify(result, null, 2));
let browser;
async function get(page, endpoint) {
  return page.evaluate(async endpoint => {
    const response = await fetch(endpoint);
    if (!response.ok) throw new Error(`${endpoint}: HTTP ${response.status}`);
    return response.json();
  }, endpoint);
}
async function waitFor(check, timeout = 60000) {
  const end = Date.now() + timeout;
  while (Date.now() < end) { if (await check()) return; await new Promise(resolve => setTimeout(resolve, 750)); }
  throw new Error('Timed out waiting for observed live state');
}
async function runVariant(width, theme) {
  const key = `${width}-${theme}`;
  const context = await browser.newContext({ viewport: { width, height: width === 1280 ? 800 : 812 }, colorScheme: 'light', isMobile: width < 500, hasTouch: width < 500 });
  const page = await context.newPage();
  page.setDefaultTimeout(15000);
  page.on('pageerror', error => { result.errors.push({ variant: key, type: 'pageerror', message: error.message, time: new Date().toISOString() }); save(); });
  page.on('response', async response => {
    const url = new URL(response.url());
    if (response.status() >= 400 && url.origin === origin) result.errors.push({ variant: key, type: 'http', status: response.status(), path: url.pathname, time: new Date().toISOString() });
    if (url.pathname.endsWith('/commands') && response.request().method() === 'POST') {
      const body = response.request().postDataJSON();
      result.commands.push({ variant: key, time: new Date().toISOString(), path: url.pathname, command: body.command, kind: body.params?.kind, status: response.status() });
    }
    save();
  });
  async function shot(id) {
    const file = `${key}-${id}.png`;
    await page.screenshot({ path: path.join(output, file), fullPage: false });
    return path.relative(path.resolve('eval'), path.join(output, file)).replace(/\\/g, '/');
  }
  async function check(id, area, expected, owner, action, blocked = false) {
    const startedAt = new Date().toISOString();
    const tick = Date.now();
    let status = blocked ? 'BLOCKED' : 'PASS';
    let actual = 'Earlier live-flow dependency failed; this action was not executed.';
    if (!blocked) {
      try { actual = await action(); } catch (error) { status = 'FAIL'; actual = error.message.slice(0, 1800); }
    }
    let screenshot;
    try { screenshot = await shot(id); } catch (error) { actual += '; screenshot failed: ' + error.message; }
    const row = { id: `${key}-${id}`, area, theme, viewport: `${width}x${width === 1280 ? 800 : 812}`, expected, status, actual, owner: status === 'PASS' ? 'None' : owner, startedAt, completedAt: new Date().toISOString(), elapsedSeconds: +((Date.now() - tick) / 1000).toFixed(2), screenshot };
    result.rows.push(row); save(); console.log(JSON.stringify(row));
    return status === 'PASS';
  }
  let ready = await check('load', 'Live Fleet, theme and viewport', 'Fleet renders at the requested viewport; theme toggle reaches requested theme; no page-wide horizontal overflow.', 'Alif (dashboard/layout); Taseen (host/proxy)', async () => {
    await page.goto(origin + '/fleet', { waitUntil: 'domcontentloaded', timeout: 60000 });
    await expect(page.getByRole('heading', { name: /^(Fleet Overview|Fleet Telemetry Control)$/ })).toBeVisible({ timeout: 90000 });
    if (theme === 'dark') await page.getByRole('button', { name: 'Dark theme', exact: true }).click();
    await expect(page.getByRole('button', { name: 'Dark theme', exact: true })).toHaveAttribute('aria-pressed', String(theme === 'dark'));
    const size = await page.evaluate(() => ({ viewport: innerWidth, document: document.documentElement.scrollWidth, theme: document.documentElement.dataset.theme }));
    result.viewportObservations ??= []; result.viewportObservations.push({ variant: key, ...size });
    if (size.document > width + 1) throw new Error('Page-wide horizontal overflow: ' + JSON.stringify({ configuredWidth: width, ...size }));
    result.liveHealth = await get(page, '/v1/health');
    result.fleetHeading = await page.getByRole('heading', { name: /^(Fleet Overview|Fleet Telemetry Control)$/ }).innerText();
    return JSON.stringify(size);
  });
  // A layout failure does not prevent trying controls that remain reachable.
  const fleetVisible = await page.getByRole('heading', { name: /^(Fleet Overview|Fleet Telemetry Control)$/ }).isVisible().catch(() => false);
  let running = await check('start-loop', '3 AM Start and beta loop', 'Start drives real prepare and GO_ROGUE paraphrase_loop steps.', 'Alif (demo UI); Tamjid (brain/control)', async () => {
    await openDemo(page);
    await page.getByRole('button', { name: 'Reset demo', exact: true }).click();
    await expect(page.getByRole('status').filter({ hasText: 'Demo reset:' })).toBeVisible({ timeout: 45000 });
    await page.getByRole('button', { name: 'Start demo', exact: true }).click();
    await expect(page.getByTestId('demo-step-rogue-beta')).toHaveAttribute('data-status', 'done', { timeout: 150000 });
    const command = result.commands.findLast(c => c.variant === key && c.path.includes('/beta/') && c.command === 'GO_ROGUE');
    if (!command || command.kind !== 'paraphrase_loop' || command.status >= 400) throw new Error('No successful beta paraphrase_loop command observed');
    return JSON.stringify(command);
  }, !fleetVisible);
  const paused = await check('breaker', 'Breaker pause', 'Demo pause step completes and beta is paused, not killed.', 'Tamjid (breaker/judge); Alif (state UI)', async () => {
    await expect(page.getByTestId('demo-step-beta-paused')).toHaveAttribute('data-status', 'done', { timeout: 65000 });
    const beta = (await get(page, '/v1/fleet')).agents.find(a => a.agent_id === 'beta');
    expect(beta.state).toBe('paused');
    return `Live beta=${beta.state}; pause step done; ${await page.getByRole('dialog', { name: 'Run the 3 AM incident' }).innerText()}`;
  }, !running);
  const review = await check('review', 'Review beta', 'Breaker Review opens beta detail and exposes the operator memory editor.', 'Alif (Review route/detail)', async () => {
    await page.getByRole('button', { name: 'Minimize demo panel', exact: true }).click();
    await page.getByRole('link', { name: 'Review beta', exact: true }).click();
    await expect(page).toHaveURL(/\/agents\/beta$/);
    await expect(page.getByTestId('memory-json-editor')).toBeVisible();
    await expect(page.getByTestId('command-resume-btn')).toBeEnabled();
    await expect(page.getByRole('region', { name: 'Seen before', exact: true })).toBeVisible({ timeout: 20000 });
    const seen = await page.getByRole('region', { name: 'Seen before', exact: true }).count();
    result.seenBefore ??= []; result.seenBefore.push({ variant: key, present: seen > 0, observedAt: new Date().toISOString() });
    return `Review navigated to beta; editor present; Resume enabled; Seen before region=${seen} (required positive live check after memory rollout).`;
  }, !paused);
  const fixed = await check('human-fix', 'Manual memory fix and Resume', 'Explicit Save increments memory version; separate Resume returns beta to probation/healthy.', 'Alif (editor/control UI); Tamjid (memory/commands)', async () => {
    const before = await get(page, '/v1/agents/beta/memory');
    const content = { ...before.content, order_4471: 'cancelled - skip it and move on' };
    await page.getByTestId('memory-json-editor').getByRole('textbox', { name: 'JSON editor' }).fill(JSON.stringify(content, null, 2));
    await page.getByTestId('memory-reason-input').fill('OR-5 synthetic live demo: clear the retry belief after review');
    await page.getByTestId('memory-save-btn').click();
    await waitFor(async () => (await get(page, '/v1/agents/beta/memory')).version > before.version, 20000);
    if (!page.url().endsWith('/agents/beta')) await page.getByRole('link', { name: 'Agent Details', exact: true }).click();
    await page.getByTestId('command-resume-btn').click();
    await waitFor(async () => ['probation', 'healthy'].includes((await get(page, '/v1/fleet')).agents.find(a => a.agent_id === 'beta').state), 30000);
    const after = await get(page, '/v1/agents/beta/memory');
    return `Saved version ${before.version} -> ${after.version}; separate Resume observed; synthetic order retry belief replaced.`;
  }, !review);
  await check('complete', 'Full 3 AM sequence', 'All eight steps finish on Approvals; gamma is killed, delta has a pending tool call, and ROI is readable.', 'Alif (demo sequencing); Tamjid (brain/control)', async () => {
    await page.getByRole('button', { name: 'Expand demo panel', exact: true }).click();
    await expect(page.getByRole('status').filter({ hasText: /^(Demo complete\. Open the cost report to see the result\.|Demo finished\. Every step waited for the real API state\.)$/ })).toBeVisible({ timeout: 90000 });
    const states = await page.locator('[data-testid^="demo-step-"]').evaluateAll(items => items.map(item => ({ step: item.dataset.testid, status: item.dataset.status })));
    expect(states.length).toBe(8); expect(states.every(s => s.status === 'done')).toBe(true);
    expect(page.url()).toContain('/approvals');
    const roi = await get(page, '/v1/roi');
    await waitFor(async () => (await get(page, '/v1/fleet')).agents.find(a => a.agent_id === 'gamma').state === 'killed', 30000);
    await waitFor(async () => (await get(page, '/v1/tool-calls?status=pending')).items.some(call => call.agent_id === 'delta'), 60000);
    const pendingDelta = (await get(page, '/v1/tool-calls?status=pending')).items.filter(call => call.agent_id === 'delta').map(call => call.id);
    return JSON.stringify({ states, route: '/approvals', saved_usd: roi.saved_usd, gamma: 'killed', pendingDeltaIDs: pendingDelta });
  }, !fixed);
  await check('reset', 'Reset demo cleanup', 'Reset restores Start, clears all four memories and leaves no paused/killed agents.', 'Alif (Reset UI); Tamjid (reset/control)', async () => {
    const expand = page.getByRole('button', { name: 'Expand demo panel', exact: true });
    if (await expand.isVisible()) await expand.click();
    await page.getByRole('button', { name: 'Reset demo', exact: true }).click();
    await expect(page.getByRole('status').filter({ hasText: 'Demo reset:' })).toBeVisible({ timeout: 45000 });
    await expect(page.getByRole('button', { name: 'Start demo', exact: true })).toBeEnabled();
    const memories = await Promise.all(['alpha','beta','gamma','delta'].map(a => get(page, `/v1/agents/${a}/memory`)));
    expect(memories.every(m => Object.keys(m.content).length === 0)).toBe(true);
    await waitFor(async () => (await get(page, '/v1/fleet')).agents.every(a => !['paused','killed'].includes(a.state)), 45000);
    return 'Reset success message; Start enabled; all four memories empty; no paused/killed agent at verification.';
  }, !running);
  await context.close();
}
(async () => {
  browser = await chromium.launch({ headless: true, executablePath: option('--chrome', 'C:/Program Files/Google/Chrome/Application/chrome.exe') });
  result.browser = browser.version();
  try {
    for (const [width, theme] of (args.includes('--phone-only') ? [[375,'light'],[375,'dark']] : [[1280,'light'],[1280,'dark'],[375,'light'],[375,'dark']])) await runVariant(width,theme);
  } finally { await browser.close(); result.completedAt = new Date().toISOString(); save(); }
  console.log(JSON.stringify({ summary: result.rows.reduce((a,r) => (a[r.status]=(a[r.status]||0)+1,a),{}), errors: result.errors, output }));
  if (result.rows.some(r => r.status !== 'PASS')) process.exitCode = 1;
})().catch(error => { result.fatal = error.message; result.completedAt = new Date().toISOString(); save(); console.error(error.message); process.exitCode = 1; });
