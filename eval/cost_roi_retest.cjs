/* Read-only hosted AL-F4 retest. No routes, fixtures, commands, settings or deploys. */
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const assert = require('assert/strict');
const { createRequire } = require('module');
const { execFileSync } = require('child_process');
const args = process.argv.slice(2);
const option = (name, fallback) => args.includes(name) ? args[args.indexOf(name) + 1] : fallback;
if (!args.includes('--read-only-live')) throw new Error('Use --read-only-live for the authorized synthetic production audit.');
const origin = 'https://cloudsentinel-sigma.vercel.app';
const output = path.resolve(option('--output', 'eval/evidence/al-f4-live'));
if (fs.existsSync(output)) throw new Error('Choose a fresh evidence directory; existing results are preserved.');
const { chromium, expect } = createRequire(path.resolve(option('--playwright-root', 'dashboard/web'), 'package.json'))('@playwright/test');
fs.mkdirSync(output, { recursive: true });
const result = { url: origin, sourceSha: execFileSync('git', ['rev-parse', 'HEAD'], { encoding: 'utf8' }).trim(), runnerSha256: crypto.createHash('sha256').update(fs.readFileSync(__filename)).digest('hex'), startedAt: new Date().toISOString(), timezone: 'Asia/Dhaka', frontendGitSha: null, frontendShaStatus: 'Unverified: deployment inspector requires sign-in; do not infer SHA from assets or GitHub success.', rows: [], snapshots: [], errors: [], mutations: [] };
const save = () => fs.writeFileSync(path.join(output, 'results.json'), JSON.stringify(result, null, 2) + '\n');
const usd = (v, rate = false) => v == null ? '—' : rate ? `$${v.toFixed(4)}` : v >= 1e6 ? `$${(v / 1e6).toFixed(1)}M` : v >= 1e3 ? `$${(v / 1e3).toFixed(1)}k` : `$${v.toFixed(2)}`;
function expectedHeat(metrics) {
  const rows = metrics.filter(m => Number.isFinite(Date.parse(m.created_at)) && Number.isFinite(m.tokens_per_min));
  const times = [...new Set(rows.map(m => Math.floor(Date.parse(m.created_at) / 1000)))].sort((a,b) => a-b);
  assert(times.length, 'No actual metric samples');
  const start = times[0], width = Math.ceil((times.at(-1) - start + 1) / Math.min(8, times.length));
  const bucket = m => Math.floor((Math.floor(Date.parse(m.created_at) / 1000) - start) / width);
  const keys = [...new Set(rows.map(bucket))].sort((a,b) => a-b);
  const stamps = keys.map(k => new Date(Math.max(...times.filter(t => Math.floor((t-start)/width) === k)) * 1000).toISOString());
  const candidates = [stamps.map(s => s.slice(11,16)), stamps.map(s => s.slice(11,19)), stamps];
  const columns = candidates.find(c => new Set(c).size === c.length);
  const agents = [...new Set(rows.map(m => m.agent_id))].sort();
  const cells = agents.flatMap(agent => keys.map((key, i) => {
    const values = rows.filter(m => m.agent_id === agent && bucket(m) === key).map(m => m.tokens_per_min);
    return { agent: agent.toUpperCase(), column: columns[i], value: values.length ? values.reduce((a,b) => a+b,0)/values.length : null };
  }));
  return { columns, cells };
}
(async () => {
  const browser = await chromium.launch({ headless: true, executablePath: option('--chrome', 'C:/Program Files/Google/Chrome/Application/chrome.exe') });
  result.browser = browser.version();
  try {
    for (const [width, theme] of [[1280,'light'],[1280,'dark'],[375,'light'],[375,'dark']]) {
      const variant = `${width}-${theme}`;
      const context = await browser.newContext({ viewport: { width, height: width === 375 ? 812 : 800 }, isMobile: width === 375, hasTouch: width === 375 });
      const page = await context.newPage(); page.setDefaultTimeout(15000);
      const latest = {};
      page.on('pageerror', e => result.errors.push({ variant, type: 'pageerror', message: e.message }));
      page.on('request', req => { if (new URL(req.url()).origin === origin && new URL(req.url()).pathname.startsWith('/v1/') && !['GET','HEAD','OPTIONS'].includes(req.method())) result.mutations.push({ variant, method: req.method(), path: new URL(req.url()).pathname }); });
      page.on('response', async response => {
        const url = new URL(response.url());
        if (url.origin !== origin) return;
        if (response.status() >= 400) result.errors.push({ variant, type: 'http', status: response.status(), path: url.pathname });
        if (['/v1/roi','/v1/fleet','/v1/metrics'].includes(url.pathname) && response.ok()) {
          try { latest[url.pathname] = { receivedAt: new Date().toISOString(), url: url.pathname + url.search, data: await response.json() }; } catch (e) { result.errors.push({ variant, type: 'response-read', message: e.message }); }
        }
      });
      async function check(id, action) {
        const row = { id: `${variant}-${id}`, startedAt: new Date().toISOString(), status: 'PASS' };
        try { row.actual = await action(); } catch (e) { row.status = 'FAIL'; row.actual = e.message.slice(0,2200); }
        row.completedAt = new Date().toISOString(); result.rows.push(row); save(); console.log(JSON.stringify(row));
      }
      async function shot(id, locator) {
        const file = `${variant}-${id}.png`;
        if (locator) await locator.screenshot({ path: path.join(output,file) }); else await page.screenshot({ path: path.join(output,file), fullPage: true });
        return file;
      }
      await check('load', async () => {
        await page.goto(origin + '/cost', { waitUntil: 'domcontentloaded', timeout: 60000 });
        await expect(page.getByRole('heading', { name: 'Cost & ROI', exact: true })).toBeVisible({ timeout: 90000 });
        if (theme === 'dark') await page.getByRole('button', { name: 'Dark theme', exact: true }).click();
        await expect(page.getByTestId('burn-heatmap')).toBeVisible({ timeout: 90000 });
        await expect.poll(() => Boolean(latest['/v1/roi'] && latest['/v1/fleet'] && latest['/v1/metrics'])).toBe(true);
        return { theme, viewport: `${width}x${width === 375 ? 812 : 800}` };
      });
      await check('financial-scope', async () => {
        await expect.poll(async () => {
          const roi = latest['/v1/roi']?.data, fleet = latest['/v1/fleet']?.data;
          if (!roi || !fleet) return false;
          const total = await page.getByRole('region', { name: 'Total fleet spend', exact: true }).innerText();
          const tableRows = await page.getByRole('table', { name: 'Agent spend and savings', exact: true }).locator('tbody tr').evaluateAll(rows => rows.map(r => [...r.cells].map(c => c.innerText)));
          if (!total.includes(usd(roi.total_spend_usd))) return false;
          for (const [id, spend] of Object.entries(roi.spend_by_agent)) {
            const cells = tableRows.find(r => r[0] === id), agent = fleet.agents.find(a => a.agent_id === id);
            if (!cells || cells[2] !== usd(spend) || cells[3] !== usd(roi.tasks_by_agent[id]?.succeeded > 0 ? spend / roi.tasks_by_agent[id].succeeded : null, true) || !cells[4].includes(`${Math.round(agent?.budget_usd > 0 ? spend / agent.budget_usd * 100 : 0)}%`)) return false;
          }
          if (roi.cost_per_successful_task_usd > 0 && !(await page.getByRole('region', { name: 'Cost per success', exact: true }).innerText()).includes(usd(roi.cost_per_successful_task_usd,true))) return false;
          result.snapshots.push({ variant, scope: 'financial', roi: latest['/v1/roi'], fleet: latest['/v1/fleet'], totalText: total, tableRows });
          return true;
        }, { timeout: 15000 }).toBe(true);
        return { matched: 'ROI total, each agent spend, distinct cost/success and ROI spend/budget percentages', screenshot: await shot('overview') };
      });
      await check('heatmap', async () => {
        const heat = page.getByTestId('burn-heatmap');
        let observation;
        await expect.poll(async () => {
          const source = latest['/v1/metrics']; if (!source) return false;
          const expected = expectedHeat(source.data.metrics);
          const observed = await heat.evaluate(el => ({ columns: [...el.querySelectorAll('.heatmap-time')].map(e => e.textContent), cells: [...el.querySelectorAll('.heatmap-cell')].map(e => ({ label: e.getAttribute('aria-label'), level: e.getAttribute('data-level'), background: getComputedStyle(e).backgroundColor })), legend: el.querySelector('.heatmap-legend').textContent, lowColor: getComputedStyle(el).getPropertyValue('--heatmap-low').trim(), highColor: getComputedStyle(el).getPropertyValue('--heatmap-high').trim() }));
          if (JSON.stringify(observed.columns) !== JSON.stringify(expected.columns) || observed.cells.length !== expected.cells.length) return false;
          const values = expected.cells.map(c => c.value).filter(v => v !== null), low = Math.min(...values), high = Math.max(...values);
          for (let i = 0; i < expected.cells.length; i++) {
            const e = expected.cells[i], o = observed.cells[i];
            if (!o.label.startsWith(`${e.agent}, ${e.column} UTC:`)) return false;
            if (e.value === null) { if (!o.label.endsWith('No sample') || o.level !== null) return false; }
            else { const number = Number(o.label.split('UTC: ')[1].replace(' tokens/min','').replaceAll(',','')); if (Math.abs(number-e.value) > 1e-8 || Math.abs(Number(o.level) - (high === low ? 0.5 : (e.value-low)/(high-low))) > 1e-10) return false; }
          }
          const fmt = n => new Intl.NumberFormat('en-US',{maximumFractionDigits:2}).format(n);
          if (!observed.legend.includes(`${fmt(low)}–${fmt(high)}`)) return false;
          observation = { variant, scope: 'heatmap', metricsUrl: source.url, receivedAt: source.receivedAt, samples: source.data.metrics.map(({agent_id,created_at,tokens_per_min}) => ({agent_id,created_at,tokens_per_min})), expected, observed, low, high, missingCells: expected.cells.filter(c => c.value === null).length, zeroCells: values.filter(v => v === 0).length };
          return true;
        }, { timeout: 15000 }).toBe(true);
        result.snapshots.push(observation);
        return { columns: observation.observed.columns, cellCount: observation.expected.cells.length, low: observation.low, high: observation.high, missingCells: observation.missingCells, zeroCells: observation.zeroCells, colors: [observation.observed.lowColor,observation.observed.highColor], screenshot: await shot('heatmap',heat) };
      });
      await check('hover-keyboard', async () => {
        const cell = page.getByTestId('burn-heatmap').getByRole('img').first();
        const label = await cell.getAttribute('aria-label');
        await cell.hover(); await expect(page.getByRole('tooltip')).toHaveText(label);
        await page.mouse.move(0,0); await cell.focus(); await expect(cell).toBeFocused(); await expect(page.getByRole('tooltip')).toHaveText(label);
        const screenshot = await shot('keyboard-value',page.getByTestId('burn-heatmap'));
        await page.keyboard.press('Escape'); await expect(page.getByRole('tooltip')).toHaveCount(0);
        return { label, screenshot, dismissedByEscape: true };
      });
      await check('comparison-copy', async () => {
        await expect(page.getByText('Without CloudSentinel', { exact: true })).toBeVisible();
        const size = await page.evaluate(() => ({ innerWidth, clientWidth: document.documentElement.clientWidth, scrollWidth: document.documentElement.scrollWidth }));
        assert(size.scrollWidth <= width + 1, JSON.stringify(size));
        return { copy: 'Without CloudSentinel', size };
      });
      await check('by-agent', async () => {
        await page.getByRole('tab', { name: /^By agent/ }).click();
        await expect(page.getByRole('table', { name: 'Task economics', exact: true })).toBeVisible();
        await expect(page.getByTestId('agent-budget-cards')).toBeVisible();
        return { economics: await page.getByRole('table', { name: 'Task economics', exact: true }).innerText(), budgetCards: await page.getByTestId('agent-budget-cards').innerText(), screenshot: await shot('by-agent') };
      });
      result.snapshots.push({ variant, assets: await page.evaluate(() => [...document.querySelectorAll('script[src],link[rel="stylesheet"]')].map(e => e.src || e.href)) });
      await context.close();
    }
  } finally { await browser.close(); result.completedAt = new Date().toISOString(); save(); }
  console.log(JSON.stringify({ summary: result.rows.reduce((a,r) => (a[r.status]=(a[r.status]||0)+1,a),{}), errors: result.errors, mutations: result.mutations }));
  if (result.rows.some(r => r.status !== 'PASS') || result.errors.length || result.mutations.length) process.exitCode = 1;
})().catch(e => { result.fatal = e.message; save(); console.error(e); process.exitCode = 1; });
