/* OR-6: read real local UI/API state; no route mocks or hosted operations. */
const fs = require('fs');
const path = require('path');
const { performance } = require('perf_hooks');
const { chromium, expect } = require('../dashboard/web/node_modules/@playwright/test');
const args = process.argv.slice(2);
const option = (name, fallback) => args.includes(name) ? args[args.indexOf(name) + 1] : fallback;
if (!args.includes('--run-local-demo')) throw new Error('Explicit local-demo opt-in required');
const origin = option('--url', '');
const url = new URL(origin);
if (url.protocol !== 'http:' || url.hostname !== '127.0.0.1') throw new Error('Loopback HTTP only');
const output = path.resolve(option('--output', 'eval/evidence/or6'));
const count = Number(option('--runs', '3'));
if (![1, 2, 3].includes(count)) throw new Error('Choose 1 to 3 runs');
fs.mkdirSync(output, { recursive: true });
const result = { startedAt: new Date().toISOString(), timezone: 'Asia/Dhaka', origin,
  sourceSha: require('child_process').execFileSync('git', ['rev-parse', 'HEAD'], { encoding: 'utf8' }).trim(),
  runnerSha256: Object.fromEntries(['demo_rehearsal.cjs', 'demo_rehearsal.py'].map(name => [name, require('crypto').createHash('sha256').update(fs.readFileSync(path.join(__dirname, name))).digest('hex')])),
  scope: 'Local synthetic fleet through real brain and React UI; automated operator pacing, no narration',
  timing: 'Node performance.now; action durations exclude screenshots; full-flow duration includes screenshots and operator automation',
  runs: [], errors: [], commands: [] };
const save = () => fs.writeFileSync(path.join(output, 'results.json'), JSON.stringify(result, null, 2));
async function get(page, endpoint) {
  return page.evaluate(async endpoint => {
    const response = await fetch(endpoint);
    if (!response.ok) throw new Error(`${endpoint}: HTTP ${response.status}`);
    return response.json();
  }, endpoint);
}
async function until(check, timeout = 60000) {
  const end = performance.now() + timeout;
  while (performance.now() < end) {
    if (await check()) return;
    await new Promise(resolve => setTimeout(resolve, 250));
  }
  throw new Error('Timed out waiting for real API state');
}
let browser;
async function run(index) {
  const context = await browser.newContext({ viewport: { width: 1280, height: 800 }, colorScheme: 'light' });
  const page = await context.newPage();
  page.setDefaultTimeout(15000);
  const current = { index, startedAt: new Date().toISOString(), segments: [], issues: [], screenshots: [] };
  result.runs.push(current); save();
  page.on('pageerror', error => { result.errors.push({ run: index, type: 'pageerror', message: error.message }); save(); });
  page.on('response', response => {
    const target = new URL(response.url());
    if (target.origin !== origin) return;
    if (response.status() >= 400) result.errors.push({ run: index, type: 'http', path: target.pathname, status: response.status() });
    if (target.pathname.endsWith('/commands') && response.request().method() === 'POST') {
      const body = response.request().postDataJSON();
      result.commands.push({ run: index, time: new Date().toISOString(), path: target.pathname, command: body.command, kind: body.params?.kind, status: response.status() });
    }
  });
  async function segment(id, action, blocked = false) {
    const startedAt = new Date().toISOString(), start = performance.now();
    const row = { id, startedAt, status: blocked ? 'BLOCKED' : 'PASS' };
    if (blocked) row.actual = 'Earlier prerequisite failed; action not executed';
    else {
      try { row.actual = await action(); }
      catch (error) { row.status = 'FAIL'; row.actual = error.message.slice(0, 1600); }
    }
    row.elapsedSeconds = blocked ? null : +((performance.now() - start) / 1000).toFixed(3);
    row.completedAt = new Date().toISOString();
    current.segments.push(row); save(); console.log(JSON.stringify({ run: index, ...row }));
    return row.status === 'PASS';
  }
  async function shot(label) {
    const name = `run-${index}-${label}.png`;
    try { await page.screenshot({ path: path.join(output, name), fullPage: false }); current.screenshots.push(name); }
    catch (error) { current.issues.push(`Screenshot ${label}: ${error.message}`); }
    save();
  }
  let flowStart;
  try {
    const loaded = await segment('load-and-reset', async () => {
      await page.goto(origin + '/fleet', { waitUntil: 'domcontentloaded', timeout: 60000 });
      await expect(page.getByRole('link', { name: 'Review beta', exact: true })).toBeVisible({ timeout: 60000 });
      current.health = await get(page, '/v1/health');
      await page.getByRole('button', { name: 'Run the 3 AM demo', exact: true }).click();
      await page.getByRole('button', { name: 'Reset demo', exact: true }).click();
      await expect(page.getByRole('status').filter({ hasText: 'Demo reset:' })).toBeVisible({ timeout: 45000 });
      return 'Fleet visible; real reset completed before Start';
    });
    const prepared = await segment('start-and-prepare-beta', async () => {
      flowStart = performance.now(); current.demoStartedAt = new Date().toISOString();
      await page.getByRole('button', { name: 'Start demo', exact: true }).click();
      await expect(page.getByTestId('demo-step-prepare')).toHaveAttribute('data-status', 'done', { timeout: 150000 });
      return await page.getByTestId('demo-step-prepare').innerText();
    }, !loaded);
    const paused = await segment('rogue-beta-through-pause', async () => {
      await expect(page.getByTestId('demo-step-beta-paused')).toHaveAttribute('data-status', 'done', { timeout: 70000 });
      const beta = (await get(page, '/v1/fleet')).agents.find(agent => agent.agent_id === 'beta');
      expect(beta.state).toBe('paused');
      current.pauseSnapshot = await page.locator('[data-testid^="demo-step-"]').evaluateAll(nodes => nodes.map(node => ({ id: node.dataset.testid, status: node.dataset.status })));
      return 'Real beta paused; demo rogue and pause steps completed';
    }, !prepared);
    await shot(paused ? 'paused' : 'flow-issue');
    const reviewed = await segment('review-beta', async () => {
      await page.getByRole('button', { name: 'Minimize demo panel', exact: true }).click();
      await page.getByRole('link', { name: 'Review beta', exact: true }).click();
      await expect(page).toHaveURL(/\/agents\/beta$/);
      await expect(page.getByTestId('memory-json-editor')).toBeVisible();
      current.seenBefore = await page.getByRole('region', { name: 'Seen before', exact: true }).count();
      try { await expect(page.getByTestId('apply-suggestion-btn')).toBeVisible({ timeout: 5000 }); } catch { /* Record a bounded absence; do not manufacture a suggestion. */ }
      current.seenBefore = await page.getByRole('region', { name: 'Seen before', exact: true }).count();
      current.applySuggestion = await page.getByTestId('apply-suggestion-btn').count();
      return { route: '/agents/beta', seenBefore: current.seenBefore, applySuggestion: current.applySuggestion };
    }, !paused);
    const saved = await segment('review-suggestion-and-save', async () => {
      const before = await get(page, '/v1/agents/beta/memory');
      const editor = page.getByTestId('memory-json-editor').getByRole('textbox', { name: 'JSON editor' });
      if (current.applySuggestion) {
        await page.getByTestId('apply-suggestion-btn').click();
        current.suggestionDraft = JSON.parse(await editor.inputValue());
      } else current.issues.push('Apply suggestion absent after a 5-second wait; operator explicitly edits the synthetic retry belief');
      const draft = JSON.parse(await editor.inputValue());
      if (draft.order_4471 !== 'cancelled - skip it and move on') {
        if (current.applySuggestion && draft.order_4471 === before.content.order_4471) current.issues.push('Suggestion draft retained the original retry belief; operator explicitly corrected it before Save');
        await editor.fill(JSON.stringify({ ...before.content, order_4471: 'cancelled - skip it and move on' }, null, 2));
      }
      await page.getByTestId('memory-reason-input').fill('OR-6 local synthetic rehearsal: reviewed retry belief, cancel and skip');
      await page.getByTestId('memory-save-btn').click();
      await until(async () => (await get(page, '/v1/agents/beta/memory')).version > before.version, 20000);
      const after = await get(page, '/v1/agents/beta/memory');
      expect(after.content.order_4471).toBe('cancelled - skip it and move on');
      current.memoryVersions = { before: before.version, after: after.version };
      return current.memoryVersions;
    }, !reviewed);
    const resumed = await segment('separate-resume-beta', async () => {
      if (!page.url().endsWith('/agents/beta')) {
        current.issues.push('Demo advanced away from beta after Save before explicit Resume; revisited beta to resume');
        await page.goto(origin + '/agents/beta', { waitUntil: 'domcontentloaded' });
      }
      await expect(page.getByTestId('command-resume-btn')).toBeEnabled();
      await page.getByTestId('command-resume-btn').click();
      await until(async () => ['probation', 'healthy'].includes((await get(page, '/v1/fleet')).agents.find(agent => agent.agent_id === 'beta').state), 30000);
      return (await get(page, '/v1/fleet')).agents.find(agent => agent.agent_id === 'beta').state;
    }, !saved);
    const completed = await segment('gamma-delta-approvals-and-roi', async () => {
      const expand = page.getByRole('button', { name: 'Expand demo panel', exact: true });
      if (await expand.isVisible()) await expand.click();
      await expect(page.getByRole('status').filter({ hasText: 'Demo finished. Every step waited for the real API state.' })).toBeVisible({ timeout: 90000 });
      current.steps = await page.locator('[data-testid^="demo-step-"]').evaluateAll(nodes => nodes.map(node => ({ id: node.dataset.testid, status: node.dataset.status })));
      expect(current.steps.length).toBe(8); expect(current.steps.every(step => step.status === 'done')).toBe(true);
      current.demoCompletedAt = new Date().toISOString(); current.eightStepSeconds = +((performance.now() - flowStart) / 1000).toFixed(3);
      current.completionRoute = new URL(page.url()).pathname;
      await until(async () => (await get(page, '/v1/fleet')).agents.find(agent => agent.agent_id === 'gamma').state === 'killed', 60000);
      await until(async () => (await get(page, '/v1/tool-calls?status=pending')).items.some(call => call.agent_id === 'delta'), 60000);
      current.roi = await get(page, '/v1/roi');
      current.fullStateSeconds = +((performance.now() - flowStart) / 1000).toFixed(3);
      return { stepsDone: 8, gamma: 'killed', delta: 'pending approval', completionRoute: current.completionRoute, saved_usd: current.roi.saved_usd };
    }, !resumed);
    await shot(completed ? 'complete' : 'completion-issue');
    await segment('deny-held-delta-tool', async () => {
      const minimize = page.getByRole('button', { name: 'Minimize demo panel', exact: true });
      if (await minimize.isVisible()) await minimize.click();
      if (new URL(page.url()).pathname !== '/approvals') await page.getByRole('link', { name: 'Approvals Inbox', exact: true }).click();
      const call = (await get(page, '/v1/tool-calls?status=pending')).items.find(call => call.agent_id === 'delta');
      if (!call) throw new Error('No real pending delta tool call');
      await page.getByRole('button', { name: `Deny tool call ${call.id}`, exact: true }).click();
      await until(async () => (await get(page, `/v1/tool-calls/${call.id}`)).decision === 'deny', 15000);
      current.deniedToolCall = call.id;
      return { id: call.id, decision: 'deny' };
    }, !completed);
  } finally {
    await segment('reset-cleanup', async () => {
      const expand = page.getByRole('button', { name: 'Expand demo panel', exact: true });
      if (await expand.isVisible()) await expand.click();
      if (!(await page.getByRole('button', { name: 'Reset demo', exact: true }).isVisible())) await page.getByRole('button', { name: 'Run the 3 AM demo', exact: true }).click();
      await page.getByRole('button', { name: 'Reset demo', exact: true }).click();
      await expect(page.getByRole('status').filter({ hasText: 'Demo reset:' })).toBeVisible({ timeout: 45000 });
      await until(async () => (await get(page, '/v1/fleet')).agents.every(agent => !['paused', 'killed'].includes(agent.state)), 45000);
      const agents = (await get(page, '/v1/fleet')).agents;
      const memories = await Promise.all(agents.map(async agent => ({ id: agent.agent_id, content: (await get(page, `/v1/agents/${agent.agent_id}/memory`)).content })));
      expect(memories.every(memory => Object.keys(memory.content).length === 0)).toBe(true);
      current.cleanup = { states: agents.map(agent => ({ id: agent.agent_id, state: agent.state })), memoriesEmpty: true };
      return current.cleanup;
    });
    await shot('reset');
    current.completedAt = new Date().toISOString(); save(); await context.close();
  }
}
(async () => {
  browser = await chromium.launch({ headless: true, executablePath: option('--chrome', 'C:/Program Files/Google/Chrome/Application/chrome.exe') });
  result.browser = browser.version();
  try { for (let index = 1; index <= count; index++) await run(index); }
  finally { await browser.close(); result.completedAt = new Date().toISOString(); save(); }
  if (result.runs.some(run => run.segments.some(segment => segment.status !== 'PASS')) || result.errors.length) process.exitCode = 1;
})().catch(error => { result.fatal = error.message; result.completedAt = new Date().toISOString(); save(); console.error(error.message); process.exitCode = 1; });
