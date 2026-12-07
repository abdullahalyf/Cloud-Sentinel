import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { fmtCompact } from '../charts';
import { Lollipop } from '../vizExtra';

describe('Fleet token burn range', () => {
  it('fits distinct time labels and prints an integer zero', () => {
    const points = Array.from({ length: 14 }, (_, i) => ({ value: 2000 + i, label: '9:05 PM' }));
    points[13].label = 'Now';
    render(<Lollipop points={points} format={fmtCompact} />);
    const chart = screen.getByRole('img');
    const timeLabels = [...chart.querySelectorAll('[data-axis="time"]')].map((node) => node.textContent);
    expect(timeLabels).toEqual(['9:05 PM', 'Now']);
    expect(screen.getByText('0', { exact: true })).toBeInTheDocument();
  });

  it.each([[85_000, 6_200], [6_200, 85_000]])('includes a limit of %i and latest sample of %i', (limit, latest) => {
    render(<Lollipop points={[{ value: 10_500, label: 'Earlier' }, { value: latest, label: 'Now' }]}
      limit={limit} format={fmtCompact} testId="burn" />);
    const chart = screen.getByRole('img', { name: 'Samples against the limit' });
    expect(chart).toHaveAttribute('data-y-min', '0');
    expect(Number(chart.getAttribute('data-y-max'))).toBeGreaterThanOrEqual(Math.max(latest, limit));
    for (const [id, attr] of [['burn-latest', 'cy'], ['burn-limit', 'y1']]) {
      const y = Number(screen.getByTestId(id).getAttribute(attr));
      expect(y).toBeGreaterThan(14);
      expect(y).toBeLessThan(260);
    }
  });
});
