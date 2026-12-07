import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { api, ApiError } from '../../api/client';
import type { SimilarIncidentItem, VerdictRow } from '../../api/types';
import { SeenBefore, SimilarIncidents } from '../SimilarIncidents';

const item: SimilarIncidentItem = {
  doc: { doc_id: 'postmortem:32', kind: 'postmortem', agent_id: 'beta', pattern: 'semantic_loop', created_at: '2026-11-30T09:12:00Z',
    text: 'The orders API failed while beta retried the same order.', fix: 'Set memory "order_4471" to "cancelled"', outcome: 'healed' },
  score: .92, vector_score: .71, keyword_score: 1, postmortem_url: '/v1/incidents/32/postmortem',
};

function renderCard() {
  const client = new QueryClient();
  return render(<QueryClientProvider client={client}><SimilarIncidents target={{ agentId: 'beta' }} /></QueryClientProvider>);
}

afterEach(() => vi.restoreAllMocks());

describe('similar incident states', () => {
  it('shows a skeleton while matching', () => {
    vi.spyOn(api, 'getSimilarIncidents').mockImplementation(() => new Promise(() => {}));
    renderCard();
    expect(screen.getByRole('status', { name: 'Loading similar incidents' })).toBeInTheDocument();
  });

  it.each([
    [true, 'No similar incidents yet'],
    [false, 'Incident memory is off'],
  ])('handles an empty response with enabled=%s', async (enabled, message) => {
    vi.spyOn(api, 'getSimilarIncidents').mockResolvedValue({ enabled, k: 3, items: [] });
    renderCard();
    expect(await screen.findByText(message)).toBeVisible();
  });

  it('shows the endpoint, status and detail and retries', async () => {
    vi.spyOn(api, 'getSimilarIncidents')
      .mockRejectedValueOnce(new ApiError(503, 'Memory backend unavailable'))
      .mockResolvedValue({ enabled: true, k: 3, items: [item] });
    renderCard();
    const failure = await screen.findByRole('alert');
    expect(failure).toHaveTextContent('GET /v1/agents/beta/similar-incidents?k=3');
    expect(failure).toHaveTextContent('HTTP 503');
    expect(failure).toHaveTextContent('Memory backend unavailable');
    fireEvent.click(within(failure).getByRole('button', { name: 'Retry' }));
    expect(await screen.findByRole('meter', { name: 'Similarity' })).toHaveAttribute('value', '0.92');
  });

  it('caps visible results at three and links only available post-mortems', async () => {
    const items = [item, ...[1, 2, 3].map((i) => ({ ...item, doc: { ...item.doc, doc_id: `import:${i}` }, postmortem_url: null }))];
    vi.spyOn(api, 'getSimilarIncidents').mockResolvedValue({ enabled: true, k: 4, items });
    renderCard();
    const list = await screen.findByRole('list', { name: 'Ranked incident matches' });
    expect(within(list).getAllByRole('listitem')).toHaveLength(3);
    expect(within(list).getAllByRole('button')).toHaveLength(1);
  });
});

describe('historical fix callout', () => {
  const verdict: VerdictRow = {
    agent_id: 'beta', action: 'PAUSE', confidence: .93, pattern: 'semantic_loop', reason: 'Repeated lookup', source: 'claude',
    similar_incidents: [{ doc_id: item.doc.doc_id, score: .92, fix: item.doc.fix }],
  };

  it('passes a single-key proposal to the editor', () => {
    const draft = vi.fn();
    const save = vi.spyOn(api, 'putMemory');
    render(<SeenBefore verdict={verdict} onUseFix={draft} />);
    expect(screen.getByRole('heading', { name: 'Seen before: 1 similar incident' })).toBeVisible();
    fireEvent.click(screen.getByRole('button', { name: 'Use this fix' }));
    expect(draft).toHaveBeenCalledWith({ key: 'order_4471', value: 'cancelled', docId: item.doc.doc_id });
    expect(save).not.toHaveBeenCalled();
  });

  it('offers manual review for prose or reserved keys', () => {
    render(<SeenBefore verdict={{ ...verdict, similar_incidents: [
      { doc_id: 'first', score: .92, fix: 'Cap attempts and add exponential backoff.' },
      { doc_id: 'second', score: .89, fix: 'Set memory "__proto__" to "untrusted"' },
    ] }} onUseFix={vi.fn()} />);
    expect(screen.getByRole('heading', { name: 'Seen before: 2 similar incidents' })).toBeVisible();
    expect(screen.queryByRole('button', { name: 'Use this fix' })).not.toBeInTheDocument();
  });
});
