import { test, expect, type Page } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import type { AlertRow, AlertsConfigView, MemoryImportResult, UpdateAlertsConfig, VerdictRow } from './src/api/types';

test.use({ reducedMotion: "reduce" });

async function checkAxe(page: Page) {
  const { violations } = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze();
  expect(violations.map(({ id, nodes }) => ({ id, nodes: nodes.map((node) => ({ target: node.target, detail: node.failureSummary })) }))).toEqual([]);
}

test('AL-2 opens prior evidence and prefills the working editor from replay without writing', async ({ page }) => {
  const writes: string[] = [];
  page.on('request', (request) => {
    if (['PUT', 'POST'].includes(request.method()) && /\/v1\/agents\//.test(request.url())) writes.push(request.url());
  });
  await page.goto('/agents/beta');
  const matches = page.getByRole('region', { name: 'Similar past incidents' });
  await expect(matches.getByRole('listitem')).toHaveCount(3);
  await matches.getByRole('button', { name: /open post-mortem for beta/i }).click();
  await expect(page.getByRole('dialog')).toHaveText(/What worked/);
  await checkAxe(page);
  await page.keyboard.press('Escape');

  const draft = page.locator('#working-memory').getByRole('textbox', { name: 'JSON editor' });
  await page.getByRole('button', { name: 'Use this fix' }).click();
  await expect(draft).toHaveValue(/cancelled - skip it and move on/);
  await expect(writes).toEqual([]);

  // The Python mock regenerates a verdict timestamp on each request. Fix the timeline
  // timestamps so the replay exercises one recorded alert and its verdict together.
  const recorded = Date.now() - 5000;
  const alerts: AlertRow[] = [{
    id: 1, agent_id: 'beta', severity: 'warning', rule: 'loop_semantic', message: 'semantic loop score 0.85',
    created_at: new Date(recorded).toISOString(),
  }];
  const verdicts: VerdictRow[] = [{
    id: 1, agent_id: 'beta', source: 'claude', provider: 'claude', action: 'PAUSE', confidence: .93,
    pattern: 'semantic_loop', reason: 'The same order status request repeated.',
    created_at: new Date(recorded + 1000).toISOString(),
    similar_incidents: [{ doc_id: 'postmortem:1', score: .92, fix: 'Set memory "order_4471" to "cancelled - skip it and move on"' }],
  }];
  await page.route('**/v1/alerts?*', (route) => route.fulfill({ json: { items: alerts } }));
  await page.route('**/v1/verdicts?*', (route) => route.fulfill({ json: { items: verdicts } }));
  await page.getByRole('button', { name: 'Dark theme' }).click();
  const requestMatches = page.waitForRequest((request) => request.url().includes('/v1/incidents/1/similar?k=3'));
  await page.goto('/incidents');
  await requestMatches;
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await expect(matches.getByRole('listitem')).toHaveCount(2);
  await page.getByRole('slider', { name: 'Replay scrubber' }).press('End');
  await expect(page.getByRole('heading', { name: 'Seen before: 1 similar incident' })).toBeVisible();
  await checkAxe(page);
  await page.getByRole('button', { name: 'Use this fix' }).click();
  await expect(page).toHaveURL(/\/agents\/beta$/);
  await expect(draft).toBeFocused();
  await expect(draft).toHaveValue(/cancelled - skip it and move on/);
  await expect(writes).toEqual([]);
  await checkAxe(page);
});

test('AL-3 opens Settings from Ctrl+K, saves alerts and imports a history file', async ({ page }) => {
  const alertConfig: AlertsConfigView = { enabled: false, min_severity: 'warn', webhook_host: 'hooks.example.invalid', secret_set: true };
  await page.route('**/v1/alerts/config', (route) => {
    if (route.request().method() === 'PUT') {
      const changes = route.request().postDataJSON() as UpdateAlertsConfig;
      expect(changes).toEqual({ enabled: false, min_severity: 'critical', webhook_url: 'https://preview.example.invalid/receiver' });
      alertConfig.min_severity = 'critical';
      alertConfig.webhook_host = 'preview.example.invalid';
    }
    return route.fulfill({ json: alertConfig });
  });
  let testAttempts = 0;
  await page.route('**/v1/alerts/test', (route) => route.fulfill({ json: ++testAttempts === 1
    ? { ok: true, status: 200, error: '' }
    : { ok: false, status: 503, error: 'Receiver unavailable' } }));
  await page.goto('/fleet');
  await page.keyboard.press('Control+k');
  const search = page.getByRole('combobox');
  await search.fill('Settings');
  await search.press('Enter');
  await expect(page).toHaveURL(/\/settings$/);
  await expect(page.getByRole('link', { name: 'Settings', exact: true })).toHaveAttribute('aria-current', 'page');
  await expect(page.getByRole('table', { name: 'Judge providers' })).toHaveText(/Claude/);
  await checkAxe(page);

  await page.getByRole('tab', { name: 'Judge', exact: true }).press('ArrowRight');
  await expect(page.getByRole('tab', { name: 'Alerts' })).toBeFocused();
  const settings = page.getByRole('tabpanel', { name: 'Alerts' });
  await settings.getByLabel('Minimum severity').selectOption('critical');
  await settings.getByLabel('New webhook URL').fill('https://preview.example.invalid/receiver');
  await settings.getByRole('button', { name: 'Save settings' }).click();
  await expect(settings).toHaveText(/preview.example.invalid/);
  await expect(settings.getByLabel('New webhook URL')).toHaveValue('');
  await expect(settings).not.toHaveText(/\/receiver/);
  await settings.getByRole('button', { name: 'Send test alert' }).click();
  await expect(page.getByText('Test alert delivered')).toBeVisible();
  await settings.getByRole('button', { name: 'Send test alert' }).click();
  await expect(page.getByText('Test alert failed')).toBeVisible();
  await page.getByRole('button', { name: 'Dark theme' }).click();
  await checkAxe(page);

  const outcome: MemoryImportResult = { imported: 1, skipped: 2, errors: [{ line: 4, message: 'Invalid fields: created_at' }] };
  await page.route('**/v1/memory/import', (route) => {
    expect(route.request().headers()['content-type']).toContain('multipart/form-data');
    expect(route.request().postData()).toContain('history.jsonl');
    return route.fulfill({ json: outcome });
  });
  await page.getByRole('tab', { name: 'Memory import' }).click();
  await expect(page.getByRole('link', { name: 'Download sample CSV' })).toHaveAttribute('href', '/examples/incident-history.sample.csv');
  await page.getByLabel('Drop an incident history file or browse').setInputFiles({
    name: 'history.jsonl', mimeType: 'application/x-ndjson', buffer: Buffer.from('{}'),
  });
  await page.getByRole('button', { name: 'Import incidents' }).click();
  const results = page.getByRole('table', { name: 'Memory import results' });
  await expect(results.getByRole('row', { name: /Skipped 2/ })).toBeVisible();
  await expect(results).toHaveText(/Line 4.*Invalid fields: created_at/);
  await checkAxe(page);
});


test('reports authentication errors on Fleet, Agent Detail and Settings', async ({ page }) => {
  let fleetStatus = 401;
  await page.route('**/v1/**', (route) => {
    const { pathname } = new URL(route.request().url());
    const status = pathname === '/v1/fleet' ? fleetStatus : ['/v1/agents/beta', '/v1/judge/providers'].includes(pathname) ? 401 : 200;
    return status === 200 ? route.continue() : route.fulfill({
      status, json: { detail: status === 401 ? 'missing or wrong X-CS-Token' : 'temporary API failure' },
    });
  });

  await page.goto('/fleet');
  const banner = page.getByRole('alert').filter({ hasText: 'API authentication required' });
  await expect(banner).toBeVisible();
  await expect(page.getByText('0 of 0 agents running')).toHaveCount(0);
  await expect(page.getByTestId('kpi-saved')).toHaveCount(0);

  fleetStatus = 503;
  const failed = page.waitForResponse((response) => response.url().endsWith('/v1/fleet') && response.status() === 503);
  await page.getByRole('button', { name: 'Refresh telemetry data' }).click();
  await failed;
  await expect(banner).toBeVisible();

  fleetStatus = 200;
  await page.getByRole('button', { name: 'Refresh telemetry data' }).click();
  await expect(page.getByRole('table', { name: 'Agents' })).toBeVisible();
  await expect(banner).toHaveCount(0);

  await page.goto('/agents/beta');
  await expect(page.getByRole('region', { name: 'Safety Engine Verdict' }).getByRole('alert')).toContainText('401');
  await page.goto('/settings');
  await expect(page.getByRole('alert')).toContainText('401');
});

test('hides previously loaded Fleet data when a secondary request returns 401', async ({ page }) => {
  await page.goto('/fleet');
  await expect(page.getByTestId('fleet-agent-grid')).toBeVisible();
  await page.route('**/v1/metrics?*', (route) => route.fulfill({
    status: 401, json: { detail: 'missing or wrong X-CS-Token' },
  }));
  await page.getByRole('button', { name: 'Refresh telemetry data' }).click();
  await expect(page.getByRole('alert').filter({ hasText: 'API authentication required' })).toBeVisible();
  await expect(page.getByTestId('fleet-agent-grid')).toHaveCount(0);
  await expect(page.getByTestId('kpi-saved')).toHaveCount(0);
});

test('Agent Detail refreshes an enabled empty match list without navigation', async ({ page }) => {
  let requests = 0;
  await page.route('**/v1/agents/beta/similar-incidents?*', async (route) => {
    requests += 1;
    if (requests === 1) {
      await route.fulfill({ json: { agent_id: 'beta', enabled: true, k: 3, items: [] } });
    } else {
      await route.continue();
    }
  });
  await page.goto('/agents/beta');
  await expect(page.getByText('No similar incidents yet')).toBeVisible();
  await expect(page.getByRole('list', { name: 'Ranked incident matches' })).toBeVisible({ timeout: 12_000 });
  expect(requests).toBeGreaterThanOrEqual(2);
});
