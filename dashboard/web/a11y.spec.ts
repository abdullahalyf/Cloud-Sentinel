import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

const routes = ['/fleet', '/agents/beta', '/approvals', '/incidents', '/cost', '/graph', '/settings'];

for (const route of routes) {
  for (const theme of ['light', 'dark']) {
    test(`axe: ${route} in ${theme} mode`, async ({ page }) => {
      await page.addInitScript((value) => localStorage.setItem('cloudsentinel-theme', value), theme);
      await page.goto(route, { waitUntil: 'networkidle' });
      await expect(page.locator('html')).toHaveAttribute('data-theme', theme);
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
      const results = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa']).analyze();
      const summary = results.violations.map((v) =>
        `${v.id} (${v.impact}): ${v.nodes.map((n) => `${n.target.join(' ')} → ${n.any[0]?.message ?? ''}`).join(' | ')}`
      );
      expect(summary, summary.join('\n')).toEqual([]);
    });
  }
}


for (const theme of ['light', 'dark']) {
  for (const viewport of [{ width: 1280, height: 800 }, { width: 1920, height: 1080 }]) {
    test(`populated Fleet accessibility and layout at ${viewport.width} in ${theme}`, async ({ page }) => {
      await page.setViewportSize(viewport);
      await page.addInitScript((value) => localStorage.setItem('cloudsentinel-theme', value), theme);
      await page.goto('/fleet');
      await expect(page.locator('html')).toHaveAttribute('data-theme', theme);
      const table = page.getByRole('table', { name: 'Agents' });
      await expect(table.getByTestId('agent-card-beta')).toBeVisible();
      await expect(table.getByRole('columnheader', { name: 'Action' })).toBeVisible();
      await page.evaluate(() => document.fonts.ready);
      const grid = page.getByTestId('fleet-agent-grid');
      expect(await grid.evaluate((element) => {
        const bounds = element.getBoundingClientRect();
        const controls = [...element.querySelectorAll('tbody .state-badge, tbody .btn-sm')];
        return controls.length > 0 && element.scrollWidth <= element.clientWidth + 1 && controls.every((control) => {
          const rect = control.getBoundingClientRect();
          return rect.left >= bounds.left - 1 && rect.right <= bounds.right + 1;
        });
      })).toBe(true);
      for (const status of [page.getByTestId('command-bar-date'), page.getByTestId('demo-mode-badge')]) {
        await expect(status).toBeVisible();
        expect(await status.evaluate((element) => {
          const text = document.createRange();
          text.selectNodeContents(element);
          const bounds = element.closest('header')!.getBoundingClientRect();
          const lines = [...text.getClientRects()];
          return lines.length > 0 && lines.every((rect) => rect.top === lines[0].top && rect.right <= bounds.right);
        })).toBe(true);
      }
      for (const label of ['Saved', 'Intervention']) {
        await expect(page.getByRole('link').filter({ hasText: label })).toHaveAccessibleName(
          new RegExp(`^${label.replace('$', '\\$')}`),
        );
      }
      const unit = page.getByRole('region', { name: 'Burn rate' }).locator('.kpi-unit');
      await expect(unit).toHaveText('/min');
      expect(await unit.evaluate((element) => {
        const card = element.closest('.card')!.getBoundingClientRect();
        const value = element.getBoundingClientRect();
        return value.left >= card.left && value.right <= card.right && value.bottom <= card.bottom;
      })).toBe(true);

      const nav = page.getByRole('navigation', { name: 'Main Navigation' });
      const home = nav.getByRole('link', { name: 'CloudSentinel home' });
      await expect(home).toHaveAttribute('href', '/fleet');
      await page.keyboard.press('Tab');
      await expect(home).toBeFocused();
      await expect(home).toHaveCSS('outline-style', 'solid');
      const collapse = nav.getByRole('button', { name: 'Collapse sidebar' });
      await expect(collapse).toHaveText('Collapse');
      const lastLink = await nav.getByRole('link', { name: 'Fleet Graph' }).boundingBox();
      const toggle = await collapse.boundingBox();
      expect(lastLink!.y + lastLink!.height).toBeLessThanOrEqual(toggle!.y);
      const { violations } = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze();
      expect(violations.map(({ id, nodes }) => ({ id, nodes: nodes.map(({ target }) => target) }))).toEqual([]);
      await collapse.click();
      await expect(home).toBeVisible();
      await expect(nav.locator('.wordmark')).toBeHidden();
      await nav.getByRole('link', { name: 'Fleet Graph' }).click();
      await expect(page).toHaveURL(/\/graph$/);
      await home.click();
      await expect(page).toHaveURL(/\/fleet$/);
      await nav.getByRole('button', { name: 'Expand sidebar' }).click();
      await expect(collapse).toBeVisible();
    });
  }
}
