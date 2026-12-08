import type { AgentView, GraphEdge, GraphNode, GraphResponse } from '../api/types';

/** Layout for the fleet graph (D13): agents | tools | models, one column each, stable by id. */

export interface PlacedNode extends GraphNode {
  x: number;
  y: number;
  height: number;
}

const COLUMN: Record<GraphNode['kind'], number> = { agent: 0, tool: 1, model: 2 };
export const COL_W = 300;
const NODE_HEIGHT = 76;
const ROW_GAP = 16;
export const CALL_LANE_GAP = 12;

export function layoutGraph(g: GraphResponse, columnWidth = COL_W): PlacedNode[] {
  const cols: Record<number, GraphNode[]> = { 0: [], 1: [], 2: [] };
  g.nodes.forEach((n) => cols[COLUMN[n.kind] ?? 1].push(n));
  const outgoing = new Map<string, number>();
  const incoming = new Map<string, number>();
  for (const { source, target } of g.edges) {
    outgoing.set(source, (outgoing.get(source) ?? 0) + 1);
    incoming.set(target, (incoming.get(target) ?? 0) + 1);
  }
  const height = (node: GraphNode) => Math.max(
    NODE_HEIGHT,
    Math.max(outgoing.get(node.id) ?? 0, incoming.get(node.id) ?? 0) * CALL_LANE_GAP + 16,
  );
  const columnHeight = (nodes: GraphNode[]) => nodes.reduce((total, node) => total + height(node) + ROW_GAP, 0);
  const tallest = Math.max(...Object.values(cols).map(columnHeight));
  const out: PlacedNode[] = [];
  Object.entries(cols).forEach(([c, nodes]) => {
    const sorted = [...nodes].sort((a, b) => a.id.localeCompare(b.id));
    let y = (tallest - columnHeight(sorted)) / 2;
    for (const node of sorted) {
      const nodeHeight = height(node);
      out.push({ ...node, x: Number(c) * columnWidth, y, height: nodeHeight });
      y += nodeHeight + ROW_GAP;
    }
  });
  return out;
}

export function cyclicEdges(edges: GraphEdge[]): GraphEdge[] {
  return edges.filter((e) => e.in_cycle);
}

export function edgeWidth(e: GraphEdge): number {
  return 1 + Math.min(4, Math.sqrt(Math.max(0, e.count)) / 2);
}

/** The graph API supplies an agent-wide hint. Attribute a loop only to tools named in its verdict. */
export function confirmedGraphEdges(graph: GraphResponse, agents: readonly AgentView[]): GraphEdge[] {
  const fleet = new Map(agents.map((agent) => [agent.agent_id, agent]));
  const tools = new Map(graph.nodes.filter((node) => node.kind === 'tool').map((node) => [node.id, node.label.toLowerCase()]));
  const evidence = new Map<string, Set<string>>();
  for (const agent of fleet.values()) {
    const verdict = agent.last_verdict;
    if (agent.state === 'healthy' || !verdict || verdict.action === 'IGNORE' || verdict.pattern !== 'infinite_loop') continue;
    evidence.set(agent.agent_id, new Set(verdict.reason.toLowerCase().match(/[\w.-]+/g)?.map((word) => word.replace(/\.+$/, '')) ?? []));
  }
  return graph.edges.map((edge) => {
    const tool = tools.get(edge.target);
    return { ...edge, in_cycle: Boolean(tool && evidence.get(edge.source)?.has(tool)) };
  });
}
