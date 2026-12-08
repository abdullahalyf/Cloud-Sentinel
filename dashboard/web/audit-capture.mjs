import { chromium, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { mkdir, writeFile } from 'node:fs/promises';

const [, , phase, ...names] = process.argv;
if (!['before', 'after'].includes(phase)) {
  throw new Error('Usage: node audit-capture.mjs before|after [case ...]');
}

const origin = process.env.PLAYWRIGHT_BASE_URL || 'http://127.0.0.1:5173';
const output = new URL(`../design/shots/al-f2/${phase}/`, import.meta.url);
const response = await fetch(`${origin}/v1/roi`);
if (!response.ok) throw new Error(`Mock API returned ${response.status}`);
const idleRoi = { ...await response.json(), saved_usd: 0, interventions: 0, tool_calls_held: 0 };
const variants = [
  { name: 'fleet', route: '/fleet', ready: (page) => page.getByTestId('agent-card-alpha') },
  { name: 'agent', route: '/agents/beta', ready: (page) => page.getByRole('heading', { name: /Working Memory Editor/ }).first() },
  { name: 'approvals', route: '/approvals', ready: (page) => page.getByRole('heading', { name: /tool (call requests|overrides)/i }) },
  { name: 'incidents', route: '/incidents', ready: (page) => page.getByRole('heading', { name: /recorded incidents|detected incident alerts/i }) },
  { name: 'cost', route: '/cost', ready: (page) => page.getByTestId('roi-badge') },
  { name: 'cost-by-agent', route: '/cost', action: (page) => page.getByRole('tab', { name: 'By agent' }).click() },
  { name: 'cost-methodology', route: '/cost', action: (page) => page.getByRole('tab', { name: 'Attribution' }).click() },
  { name: 'graph', route: '/graph', ready: (page) => page.locator('.react-flow__edge-path').first() },
  { name: 'settings-judge', route: '/settings', ready: (page) => page.getByRole('table', { name: 'Judge providers' }) },
  { name: 'settings-alerts', route: '/settings?tab=alerts', ready: (page) => page.getByRole('button', { name: 'Send test alert' }) },
  { name: 'settings-import', route: '/settings?tab=import', ready: (page) => page.getByLabel('Drop an incident history file or browse') },
  { name: 'confirm-dialog', route: '/agents/alpha', action: async (page) => {
    await page.getByTestId('command-kill-btn').click();
    await expect(page.getByRole('dialog', { name: /confirm kill|terminate alpha/i })).toBeVisible();
  } },
  { name: 'demo-dialog', route: '/fleet', action: async (page) => {
    await page.getByRole('button', { name: 'Run the 3 AM demo' }).click();
    await expect(page.getByRole('dialog', { name: /3 AM incident/i })).toBeVisible();
  } },
  { name: 'toast', route: '/settings?tab=alerts', action: async (page) => {
    await page.route('**/v1/alerts/test', (request) => request.fulfill({ json: { ok: false, status: null, error: 'Local audit fixture' } }));
    await page.getByRole('button', { name: 'Send test alert' }).click();
    await expect(page.getByText('Test alert failed')).toBeVisible();
  } },
  { name: 'empty', route: '/approvals',
    setup: (page) => page.route(/\/v1\/(tool-calls|heal-proposals)\?/, (request) => request.fulfill({ json: { items: [] } })),
    ready: (page) => page.getByRole('heading', { name: /nothing waiting for a human|no tool calls to review/i }) },
  { name: 'loading', route: '/fleet', setup: (page) => page.route('**/v1/health', () => {}),
    ready: (page) => page.getByText('Connecting to the API…') },
  { name: 'error', route: '/fleet',
    setup: (page) => page.route('**/v1/metrics?*', (request) => request.fulfill({ status: 401, json: { detail: 'Authentication required' } })),
    ready: (page) => page.getByText('API authentication required') },
  { name: 'idle-fleet', route: '/fleet',
    setup: (page) => page.route('**/v1/roi', (request) => request.fulfill({ json: idleRoi })),
    ready: (page) => page.getByTestId('agent-card-alpha') },
];

const selected = names.length ? variants.filter(({ name }) => names.includes(name)) : variants;
if (names.some((requested) => !selected.some(({ name }) => name === requested))) {
  throw new Error('Unknown audit case');
}
await mkdir(output, { recursive: true });
const browser = await chromium.launch({ executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE });
const results = [];
const viewports = [{ width: 1280, height: 800 }, { width: 1920, height: 1080 }];
const combinations = ['light', 'dark'].flatMap((theme) => viewports.map((viewport) => ({ theme, viewport })));

try {
  await Promise.all(combinations.map(async ({ theme, viewport }) => {
    const context = await browser.newContext({ viewport, reducedMotion: 'reduce' });
    await context.addInitScript((value) => localStorage.setItem('cloudsentinel-theme', value), theme);
    for (const { name, route, setup, ready, action } of selected) {
      const page = await context.newPage();
      const result = { name, theme, width: viewport.width };
      try {
        await setup?.(page);
        await page.goto(`${origin}${route}`, { waitUntil: 'domcontentloaded' });
        await expect(ready ? ready(page) : page.getByRole('heading', { level: 1 })).toBeVisible({ timeout: 10_000 });
        await action?.(page);
        await page.evaluate(() => document.fonts.ready);
        const filename = `${name}-${theme}-${viewport.width}.png`;
        await page.screenshot({ path: new URL(filename, output).pathname, fullPage: true, animations: 'disabled' });
        const { violations } = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze();
        results.push({ ...result, violations: violations.map(({ id, nodes }) => ({ id, targets: nodes.map(({ target }) => target) })) });
      } catch (error) {
        results.push({ ...result, error: String(error) });
      } finally {
        await page.close();
      }
    }
    await context.close();
  }));
} finally {
  await browser.close();
}
const failures = results.filter((result) => result.error || result.violations.length);
console.log(`${results.length} cases, ${failures.length} with errors or axe findings`);
if (failures.length) console.error(JSON.stringify(failures, null, 2));
const manifest = names.length ? `results-${names.join('-')}.json` : 'results.json';
results.sort((a, b) => a.name.localeCompare(b.name) || a.theme.localeCompare(b.theme) || a.width - b.width);
await writeFile(new URL(manifest, output), JSON.stringify(results, null, 2) + '\n');
process.exitCode = failures.length ? 1 : 0;
