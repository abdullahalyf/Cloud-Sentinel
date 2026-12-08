import { render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider, useQuery } from '@tanstack/react-query';
import { expect, test } from 'vitest';
import { ApiError } from '../../api/client';
import type { HealthResponse } from '../../api/types';
import { ConnectionBanner } from '../ConnectionBanner';

function renderFailedHealth(status: number, detail: string) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  function Fleet() {
    const health = useQuery<HealthResponse>({
      queryKey: ['health'],
      queryFn: async () => { throw new ApiError(status, detail); },
    });
    return <ConnectionBanner health={health}>Fleet content</ConnectionBanner>;
  }
  render(<QueryClientProvider client={client}><Fleet /></QueryClientProvider>);
}

test('a fresh page waits when the dev proxy reports a refused connection as 502', async () => {
  renderFailedHealth(502, 'The API is temporarily unreachable.');
  expect(await screen.findByText(/Waking up/)).toBeVisible();
  expect(screen.queryByRole('alert')).toBeNull();
});

test('a real backend 500 remains visible', async () => {
  renderFailedHealth(500, 'Backend failed');
  expect(await screen.findByRole('alert')).toHaveTextContent('API Error 500: Backend failed');
  expect(screen.queryByRole('status')).toBeNull();
});
