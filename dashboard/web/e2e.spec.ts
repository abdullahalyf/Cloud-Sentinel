import { test, expect } from '@playwright/test';
import type { FleetResponse } from './src/api/types';

test.describe('Dashboard Smoke E2E Tests', () => {
  test('renders topbar, left navigation, and redirects to /fleet', async ({ page }) => {
    await page.goto('/');
    await expect(page).toHaveURL(/.*\/fleet/);

    // Verify TopBar
    await expect(page.getByText('CloudSentinel')).toBeVisible();
    await expect(page.getByTestId('demo-mode-badge')).toBeVisible();

    // Verify Navigation Links
    await expect(page.getByRole('link', { name: /Fleet Overview/i })).toBeVisible();
    await expect(page.getByRole('link', { name: /Approvals Inbox/i })).toBeVisible();
    await expect(page.getByRole('link', { name: /Incidents Replay/i })).toBeVisible();
    await expect(page.getByRole('link', { name: /Cost & ROI/i })).toBeVisible();
  });

  test('navigates to approvals inbox and displays panels', async ({ page }) => {
    await page.goto('/approvals');
    await expect(page.getByRole('heading', { name: 'Approvals Inbox' })).toBeVisible();
    await expect(page.getByText(/Tool call requests/i)).toBeVisible();
  });

  test('navigates to cost & roi and displays metrics', async ({ page }) => {
    await page.goto('/cost');
    await expect(page.getByRole('heading', { name: 'Cost & ROI' })).toBeVisible();
    await expect(page.getByText('Economic Return Summary')).toBeVisible();
  });
});

test('shows a wake-up message until the API is ready and then loads the fleet', async ({ page }) => {
  let ready = false;
  let fleetRequests = 0;
  await page.route('**/v1/fleet', (route) => {
    fleetRequests++;
    return route.continue();
  });
  await page.route('**/v1/health', (route) => ready
    ? route.continue()
    : route.fulfill({ status: 503, body: 'Starting the demo server' }));
  await page.goto('/fleet');
  await expect(page.getByText('Waking up the demo server (up to ~1 min)…', { exact: true })).toBeVisible();
  await expect(page.getByTestId('connection-lost')).toHaveCount(0);
  expect(fleetRequests).toBe(0);
  ready = true;
  await expect(page.getByRole('heading', { name: 'Fleet Overview' })).toBeVisible();
  await expect(page.getByTestId('fleet-agent-grid')).toBeVisible();
  await expect(page.getByText('Waking up the demo server (up to ~1 min)…', { exact: true })).toHaveCount(0);
});

test('explains metrics on hover and keyboard focus', async ({ page }) => {
  await page.goto('/fleet');
  const savings = page.getByTestId('kpi-saved');
  await savings.hover();
  await expect(page.getByRole('tooltip')).toHaveText('Estimated spend or value preserved by circuit breaker interventions.');
  await page.keyboard.press('Escape');
  await expect(page.getByRole('tooltip')).toHaveCount(0);

  await page.goto('/cost');
  await page.getByRole('tab', { name: 'By agent' }).click();
  const column = page.getByRole('columnheader', { name: 'Wasted' }).getByText('Wasted', { exact: true });
  await column.focus();
  await expect(page.getByRole('tooltip')).toHaveText('Spend attributed to loops and unsuccessful work.');
  await page.keyboard.press('Escape');
  await expect(page.getByRole('tooltip')).toHaveCount(0);
});

test.describe('Keyboard-only run', () => {
  test('Tab reaches an agent card and Enter opens its page; J/K and shortcuts hint show in approvals', async ({ page }) => {
    await page.goto('/fleet');
    await expect(page.getByTestId('fleet-agent-grid')).toBeVisible();
    // Tab through the page until an agent card has focus, then open it with Enter
    for (let i = 0; i < 120; i++) {
      await page.keyboard.press('Tab');
      const id = await page.evaluate(() => document.activeElement?.getAttribute('data-testid') ?? '');
      if (id.startsWith('agent-card-')) break;
    }
    const focused = await page.evaluate(() => document.activeElement?.getAttribute('data-testid') ?? '');
    expect(focused).toMatch(/^agent-card-/);
    await page.keyboard.press('Enter');
    await expect(page).toHaveURL(/\/agents\//);

    await page.goto('/approvals');
    await expect(page.getByLabel('Keyboard shortcuts')).toBeVisible();
    await page.keyboard.press('j');
    await page.keyboard.press('k');
  });
});

test('Fleet Graph shows cyclic calls and keeps its nodes in view after resizing', async ({ page }) => {
  await page.setViewportSize({ width: 1920, height: 1080 });
  await page.routeWebSocket('**/v1/stream', (socket) => socket.close());
  await page.route('**/v1/fleet', (route) => route.fulfill({
    json: { agents: [
      { agent_id: 'alpha', state: 'healthy' },
      { agent_id: 'beta', state: 'paused', last_verdict: {
        action: 'PAUSE', pattern: 'infinite_loop', reason: 'Calls orders in a cycle.',
      } },
    ] },
  }));
  await page.route('**/v1/graph?*', (route) => route.fulfill({
    json: {
      nodes: [
        { id: 'alpha', kind: 'agent', label: 'alpha' },
        { id: 'beta', kind: 'agent', label: 'beta' },
        { id: 'tool:orders', kind: 'tool', label: 'orders' },
        { id: 'model:demo', kind: 'model', label: 'demo' },
      ],
      edges: [
        { source: 'alpha', target: 'tool:orders', count: 36, in_cycle: true },
        { source: 'beta', target: 'tool:orders', count: 35, in_cycle: true },
        { source: 'beta', target: 'model:demo', count: 36, in_cycle: true },
      ],
    },
  }));
  await page.goto('/graph');
  const canvas = page.getByTestId('fleet-graph-canvas');
  await expect(page.getByTestId('fleet-graph-cycles')).toHaveText('1 cyclic edge: beta → tool:orders');
  const count = canvas.getByText('35 calls', { exact: true });
  await expect(count).toBeHidden();
  const connection = canvas.getByRole('group', { name: 'beta to tool:orders, 35 calls' });
  await connection.focus();
  await expect(count).toBeVisible();
  await page.getByRole('heading', { name: 'Fleet Graph' }).click();
  await expect(count).toBeHidden();
  await expect.poll(async () => {
    const point = await connection.locator('.react-flow__edge-interaction').evaluate((node: SVGPathElement) => {
      const { x, y } = node.getPointAtLength(24);
      const screen = new DOMPoint(x, y).matrixTransform(node.getScreenCTM()!);
      return { x: screen.x, y: screen.y };
    });
    await page.mouse.move(point.x, point.y);
    return count.isVisible();
  }).toBe(true);
  await page.mouse.move(0, 0);
  const edges = canvas.locator('.react-flow__edge-path');
  await expect(edges).toHaveCount(3);
  await expect(connection.locator('.react-flow__edge-path')).toHaveCSS('stroke-dasharray', '7px, 4px');
  for (const name of ['alpha to tool:orders, 36 calls', 'beta to model:demo, 36 calls']) {
    await expect(canvas.getByRole('group', { name }).locator('.react-flow__edge-path')).toHaveCSS('stroke-dasharray', 'none');
  }
  await expect(canvas.getByText('beta', { exact: true })).toBeVisible();

  await page.setViewportSize({ width: 960, height: 800 });
  await expect.poll(() => canvas.evaluate((element) => {
    const bounds = element.getBoundingClientRect();
    const nodes = [...element.querySelectorAll('.react-flow__node')];
    return nodes.length > 0 && nodes.every((node) => {
      const rect = node.getBoundingClientRect();
      return rect.left >= bounds.left - 1 && rect.right <= bounds.right + 1
        && rect.top >= bounds.top - 1 && rect.bottom <= bounds.bottom + 1;
    });
  })).toBe(true);
  await connection.focus();
  await expect(count).toBeInViewport();
  await expect(canvas.locator('.react-flow__edge-text:visible')).toHaveCount(1);
});

test('idle Fleet offers one demo action and keeps live spend in the budget', async ({ page }) => {
  await page.route('**/v1/roi', async (route) => {
    const response = await route.fetch();
    const roi = { ...await response.json(), saved_usd: 0, interventions: 0 };
    await route.fulfill({ response, json: roi });
  });
  await page.goto('/fleet');
  await expect(page.getByRole('region', { name: 'Try the demo' })).toBeVisible();
  const run = page.getByRole('button', { name: 'Run the 3 AM demo' });
  await expect(run).toHaveCount(1);
  await expect(page.getByTestId('kpi-saved')).toHaveCount(0);
  await expect(page.getByRole('region', { name: 'Budget' })).toContainText('Spent');
  await run.click();
  await expect(page.getByRole('dialog', { name: /3 AM incident/ })).toBeVisible();
});

test.describe('Touch layout', () => {
  test.use({ viewport: { width: 375, height: 812 }, isMobile: true, hasTouch: true });

  for (const theme of ['light', 'dark']) {
    test(`fits the dashboard and keeps demo controls tappable in ${theme}`, async ({ page }) => {
      await page.addInitScript((value) => localStorage.setItem('cloudsentinel-theme', value), theme);
      await page.routeWebSocket('**/v1/stream', (socket) => socket.close());
      const fleet = await page.request.get('/v1/fleet').then((response) => response.json()) as FleetResponse;
      await page.route('**/v1/fleet', (route) => route.fulfill({ json: {
        ...fleet,
        agents: fleet.agents.map((agent) => ({
          ...agent,
          state: agent.agent_id === 'gamma' ? 'killed' : 'healthy',
          spend_usd: 0,
          last_verdict: null,
          exact_repeats: 0,
        })),
      } }));
      await page.route('**/v1/agents/*/memory', (route) => route.fulfill({ json: { version: 1, content: {} } }));
      const commands: string[] = [];
      await page.route('**/v1/agents/*/commands', (route) => {
        commands.push(route.request().postDataJSON().command);
        return route.fulfill({ json: { id: 1, status: 'pending' } });
      });

      const assertFits = async () => {
        await expect.poll(() => page.evaluate(() => ({
          viewport: window.innerWidth,
          document: document.documentElement.scrollWidth,
        }))).toEqual({ viewport: 375, document: 375 });
      };

      await page.goto('/fleet');
      await expect(page.locator('html')).toHaveAttribute('data-theme', theme);
      await expect(page.getByTestId('agent-card-gamma')).toBeVisible();
      const gamma = page.locator('.fleet-breaker-row').filter({ hasText: 'GAMMA' });
      await expect(gamma).toContainText(/killed/i);
      await expect(gamma).not.toContainText(/unavailable/i);
      await expect(gamma.locator('time')).toHaveCount(0);
      await assertFits();

      const nav = page.getByRole('navigation', { name: 'Main Navigation' });
      const home = nav.getByRole('link', { name: 'CloudSentinel home' });
      const open = nav.getByRole('button', { name: 'Open navigation' });
      await expect(home).toHaveAttribute('href', '/fleet');
      await expect(open).toHaveAttribute('aria-expanded', 'false');
      await open.tap();
      const close = nav.getByRole('button', { name: 'Close navigation' });
      await expect(close).toHaveAttribute('aria-expanded', 'true');
      await assertFits();
      await nav.getByRole('link', { name: 'Agent Details' }).tap();
      await expect(page).toHaveURL(/\/agents\/beta$/);
      await expect(open).toBeVisible();
      await home.tap();
      await expect(page).toHaveURL(/\/fleet$/);

      // The open navigation stays behind the demo and both actions receive real touch events.
      await open.tap();
      await page.getByRole('button', { name: 'Run the 3 AM demo', exact: true }).tap();
      const dialog = page.getByRole('dialog', { name: /3 AM incident/ });
      await dialog.getByRole('button', { name: 'Start demo', exact: true }).tap();
      await expect.poll(() => commands).toContain('GO_ROGUE');
      await dialog.getByRole('button', { name: 'Reset demo', exact: true }).tap();
      await expect(dialog.getByRole('status')).toContainText('Demo reset:');
      await dialog.getByRole('button', { name: 'Close demo panel' }).tap();

      for (const route of ['/agents/beta', '/approvals', '/incidents', '/cost', '/graph', '/settings?tab=import']) {
        await page.goto(route);
        await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
        if (route === '/agents/beta') await expect(page.getByTestId('memory-json-editor')).toBeVisible();
        if (route === '/incidents') await expect(page.getByLabel('Replay scrubber')).toBeVisible();
        if (route === '/cost') {
          await expect(page.getByTestId('roi-badge')).toBeVisible();
          await assertFits();
          for (const name of ['By agent', 'Attribution']) {
            await page.getByRole('tab', { name }).tap();
            await assertFits();
          }
        }
        if (route === '/graph') await expect(page.locator('.react-flow__node').first()).toBeVisible();
        await assertFits();
      }
    });
  }
});

test('Cost & ROI scales token usage and reconciles agent spend with the fleet total', async ({ page }) => {
  await page.routeWebSocket('**/v1/stream', (socket) => socket.close());
  const roi = await page.request.get('/v1/roi').then((response) => response.json());
  await page.route('**/v1/roi', (route) => route.fulfill({ json: {
    ...roi, total_spend_usd: 0.88, spend_by_agent: { alpha: 0.32, beta: 0.56 },
    cost_per_successful_task_usd: 0.0021,
    tasks_by_agent: { alpha: { ...roi.tasks_by_agent.alpha, succeeded: 160, cost_per_success_usd: 0.002 } },
  } }));
  await page.route('**/v1/fleet', (route) => route.fulfill({ json: { agents: [
    { agent_id: 'alpha', budget_usd: 1, spend_usd: 0 },
    { agent_id: 'beta', budget_usd: 1, spend_usd: 0 },
  ] } }));
  await page.route('**/v1/metrics?*', (route) => route.fulfill({ json: { metrics: [
    { agent_id: 'alpha', created_at: '2026-12-08T23:40:04Z', tokens_per_min: 1234 },
    { agent_id: 'alpha', created_at: '2026-12-08T23:40:28Z', tokens_per_min: 3981 },
    { agent_id: 'beta', created_at: '2026-12-08T23:40:28Z', tokens_per_min: 2469 },
  ] } }));
  await page.goto('/cost');

  const heatmap = page.getByTestId('burn-heatmap');
  await expect(heatmap.getByText('Low → high tokens/min')).toBeVisible();
  await expect(heatmap.getByText('23:40:04', { exact: true })).toHaveCount(1);
  await expect(heatmap.getByText('23:40:28', { exact: true })).toHaveCount(1);
  const low = heatmap.getByRole('img', { name: /ALPHA.*1,234 tokens\/min/ });
  const high = heatmap.getByRole('img', { name: /ALPHA.*3,981 tokens\/min/ });
  await expect(low).toHaveAttribute('data-level', '0');
  await expect(high).toHaveAttribute('data-level', '1');
  await expect(heatmap.getByRole('img', { name: /BETA.*No sample/ })).not.toHaveAttribute('data-level', /.+/);
  await high.hover();
  await expect(page.getByRole('tooltip')).toHaveText(/3,981 tokens\/min/);
  await page.mouse.move(0, 0);
  await low.focus();
  await expect(page.getByRole('tooltip')).toHaveText(/1,234 tokens\/min/);
  await page.keyboard.press('Escape');
  await expect(page.getByRole('tooltip')).toHaveCount(0);

  await expect(page.getByRole('region', { name: 'Total fleet spend' })).toContainText('$0.88');
  await expect(page.getByRole('region', { name: 'Cost per success' })).toContainText('$0.0021');
  const table = page.getByRole('table', { name: 'Agent spend and savings' });
  const alpha = table.getByRole('row', { name: /^alpha/ });
  await expect(alpha.getByRole('cell', { name: '$0.32', exact: true })).toBeVisible();
  await expect(alpha.getByRole('cell', { name: '$0.0020', exact: true })).toBeVisible();
  await expect(table.getByRole('row', { name: /^beta/ }).getByRole('cell', { name: '$0.56' })).toBeVisible();
  await expect(page.getByText('Without CloudSentinel', { exact: true })).toBeVisible();

  await page.getByRole('tab', { name: 'By agent' }).click();
  const economics = page.getByRole('table', { name: 'Task economics', exact: true });
  await expect(economics.getByRole('row', { name: /^alpha/ }).getByRole('cell', { name: '$0.0020', exact: true })).toBeVisible();
});
