import { test, expect } from '@playwright/test';

test.describe('Dashboard Smoke E2E Tests', () => {
  test('renders topbar, left navigation, and redirects to /fleet', async ({ page }) => {
    await page.goto('/');
    await expect(page).toHaveURL(/.*\/fleet/);

    // Verify TopBar
    await expect(page.getByText('CloudSentinel')).toBeVisible();
    await expect(page.getByText('v2')).toBeVisible();

    // Verify Navigation Links
    await expect(page.getByRole('link', { name: /Fleet Overview/i })).toBeVisible();
    await expect(page.getByRole('link', { name: /Approvals Inbox/i })).toBeVisible();
    await expect(page.getByRole('link', { name: /Incidents Replay/i })).toBeVisible();
    await expect(page.getByRole('link', { name: /Cost & ROI/i })).toBeVisible();
  });

  test('navigates to approvals inbox and displays panels', async ({ page }) => {
    await page.goto('/approvals');
    await expect(page.getByText('Human-in-the-Loop Approvals Inbox')).toBeVisible();
    await expect(page.getByText(/Pending Tool Overrides/i)).toBeVisible();
  });

  test('navigates to cost & roi and displays metrics', async ({ page }) => {
    await page.goto('/cost');
    await expect(page.getByText('Cost Burn-Down & ROI Attribution')).toBeVisible();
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
  await expect(page.getByRole('heading', { name: 'Fleet Telemetry Control' })).toBeVisible();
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
  await page.route('**/v1/fleet', async (route) => {
    const response = await route.fetch();
    const fleet = await response.json();
    const beta = fleet.agents.find((agent: { agent_id: string }) => agent.agent_id === 'beta');
    beta.state = 'paused';
    beta.last_verdict = { action: 'PAUSE', pattern: 'infinite_loop', reason: 'Calls orders in a cycle.' };
    await route.fulfill({ response, json: fleet });
  });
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
  await expect(canvas.getByText('35 calls', { exact: true })).toBeVisible();
  const edges = canvas.locator('.react-flow__edge-path');
  await expect(edges).toHaveCount(3);
  await expect(edges.nth(0)).toHaveCSS('stroke-dasharray', 'none');
  await expect(edges.nth(1)).toHaveCSS('stroke-dasharray', '7px, 4px');
  await expect(edges.nth(2)).toHaveCSS('stroke-dasharray', 'none');
  await expect(canvas.getByText('beta', { exact: true })).toBeVisible();

  await page.setViewportSize({ width: 960, height: 800 });
  await expect.poll(() => canvas.evaluate((element) => {
    const bounds = element.getBoundingClientRect();
    const nodes = [...element.querySelectorAll('.react-flow__node, .react-flow__edge-text')];
    return nodes.length > 0 && nodes.every((node) => {
      const rect = node.getBoundingClientRect();
      return rect.left >= bounds.left - 1 && rect.right <= bounds.right + 1
        && rect.top >= bounds.top - 1 && rect.bottom <= bounds.bottom + 1;
    });
  })).toBe(true);
  const labelBounds = await canvas.locator('.react-flow__edge-text').evaluateAll((elements) => elements.map((element) => {
    const { left, right, top, bottom } = element.getBoundingClientRect();
    return { left, right, top, bottom };
  }));
  expect(labelBounds).toHaveLength(3);
  for (const [i, a] of labelBounds.entries()) {
    expect(labelBounds.slice(i + 1).every((b) =>
      a.right <= b.left || b.right <= a.left || a.bottom <= b.top || b.bottom <= a.top)).toBe(true);
  }
});
