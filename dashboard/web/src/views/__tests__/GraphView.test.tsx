import { describe, it, expect, vi } from 'vitest';
import { render, screen, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { GraphView } from '../GraphView';
import { layoutGraph, cyclicEdges, edgeWidth, COL_W } from '../../utils/fleetGraph';
import { api } from '../../api/client';
import type { AgentView, GraphResponse } from '../../api/types';

const loopVerdict = {
  action: 'PAUSE',
  pattern: 'infinite_loop',
  reason: 'Calls orders_api in a cycle and the last 3 calls all failed.',
} as const;

const graph: GraphResponse = {
  nodes: [
    { id: 'beta', kind: 'agent', label: 'beta' },
    { id: 'alpha', kind: 'agent', label: 'alpha' },
    { id: 'tool:orders_api', kind: 'tool', label: 'orders_api' },
    { id: 'model:sim', kind: 'model', label: 'sim' },
  ],
  edges: [
    { source: 'alpha', target: 'model:sim', count: 20, in_cycle: false },
    { source: 'beta', target: 'tool:orders_api', count: 40, in_cycle: true },
  ],
};

describe('fleet graph layout', () => {
  it('puts agents, tools and models in their own columns, sorted by id', () => {
    const placed = layoutGraph(graph);
    const byId = Object.fromEntries(placed.map((n) => [n.id, n]));
    expect(byId.alpha.x).toBe(0);
    expect(byId['tool:orders_api'].x).toBe(COL_W);
    expect(byId['model:sim'].x).toBe(COL_W * 2);
    expect(byId.alpha.y).toBeLessThan(byId.beta.y);
  });

  it('finds cyclic edges and encodes call volume independently of cycles', () => {
    expect(cyclicEdges(graph.edges).map((e) => e.source)).toEqual(['beta']);
    expect(edgeWidth(graph.edges[1])).toBeGreaterThan(edgeWidth(graph.edges[0]));
    expect(edgeWidth({ ...graph.edges[0], count: 1 })).toBeLessThan(edgeWidth(graph.edges[0]));
    expect(edgeWidth({ ...graph.edges[1], in_cycle: false })).toBe(edgeWidth(graph.edges[1]));
  });
});

describe('GraphView', () => {
  const wrap = () =>
    render(
      <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
        <GraphView />
      </QueryClientProvider>
    );

  it('includes inactive fleet agents and renders cyclic edges as dashed calls', async () => {
    vi.spyOn(api, 'getFleet').mockResolvedValue({
      agents: [
        { agent_id: 'offline', state: 'paused' } as AgentView,
        { agent_id: 'alpha', state: 'healthy', last_verdict: loopVerdict } as AgentView,
        { agent_id: 'beta', state: 'paused', last_verdict: loopVerdict } as AgentView,
      ],
    });
    vi.spyOn(api, 'getGraph').mockResolvedValue({
      ...graph,
      edges: [
        ...graph.edges,
        { source: 'alpha', target: 'tool:orders_api', count: 40, in_cycle: true },
        { source: 'beta', target: 'model:sim', count: 40, in_cycle: true },
      ],
    });
    wrap();
    const offline = await screen.findByText('offline');
    expect(within(offline.parentElement!).getByText('paused')).toBeInTheDocument();
    expect(await screen.findByTestId('fleet-graph-cycles')).toHaveTextContent('1 cyclic edge: beta → tool:orders_api');
  });

  it('shows the empty state', async () => {
    vi.spyOn(api, 'getGraph').mockResolvedValue({ nodes: [], edges: [] });
    wrap();
    expect(await screen.findByText('No calls recorded')).toBeInTheDocument();
  });
});
