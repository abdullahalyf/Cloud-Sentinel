import type { MetricRow } from '../api/types';

/**
 * Fleet burn velocity from real metric rows: per agent sort by time, align the series from the
 * newest sample backwards, and add the agents up (tokens per minute). Nothing is invented: if there
 * are fewer than two samples the caller shows an empty state.
 */
export interface BurnSeries {
  values: number[];
  labels: string[];
}

export function aggregateBurn(metrics: MetricRow[], max = 40): BurnSeries {
  return aggregateField(metrics, 'tokens_per_min', max);
}

type NumericField = 'tokens_per_min' | 'usd_per_min' | 'spend_usd' | 'loop_score' | 'calls_per_sec';

/** Same alignment as aggregateBurn, for any numeric metric field. */
export function aggregateField(metrics: MetricRow[], field: NumericField, max = 40): BurnSeries {
  const byAgent = new Map<string, MetricRow[]>();
  metrics.forEach((m) => byAgent.set(m.agent_id, [...(byAgent.get(m.agent_id) ?? []), m]));
  const lists = [...byAgent.values()].map((rows) =>
    [...rows].sort((a, b) => new Date(a.created_at).getTime() - new Date(b.created_at).getTime())
  );
  const len = Math.min(max, Math.max(0, ...lists.map((l) => l.length)));
  const values: number[] = [];
  const labels: string[] = [];
  for (let k = len; k >= 1; k--) {
    let sum = 0;
    let label = '';
    lists.forEach((l) => {
      const row = l[l.length - k];
      if (row) {
        sum += (row[field] as number) || 0;
        label = label || new Date(row.created_at).toLocaleTimeString();
      }
    });
    values.push(sum);
    labels.push(label);
  }
  return { values, labels };
}

/** Average tokens/min in shared time buckets. Missing samples stay distinct from zero. */
export function burnHeatmap(metrics: MetricRow[], cols = 8): { rows: string[]; cols: string[]; values: (number | null)[][] } {
  const samples = metrics.map((metric) => ({ metric, time: Math.floor(Date.parse(metric.created_at) / 1000) }))
    .filter(({ time, metric }) => Number.isFinite(time) && Number.isFinite(metric.tokens_per_min));
  if (!samples.length || cols < 1) return { rows: [], cols: [], values: [] };

  const times = [...new Set(samples.map(({ time }) => time))].sort((a, b) => a - b);
  const start = times[0];
  const width = Math.ceil((times[times.length - 1] - start + 1) / Math.min(cols, times.length));
  const bucketFor = (time: number) => Math.floor((time - start) / width);
  const bucketEnds = new Map(times.map((time) => [bucketFor(time), time]));
  const buckets = [...bucketEnds.keys()];
  const totals = new Map<string, Map<number, { sum: number; count: number }>>();
  for (const { metric, time } of samples) {
    const bucket = bucketFor(time);
    const agent = totals.get(metric.agent_id) ?? new Map();
    const total = agent.get(bucket) ?? { sum: 0, count: 0 };
    agent.set(bucket, { sum: total.sum + metric.tokens_per_min, count: total.count + 1 });
    totals.set(metric.agent_id, agent);
  }

  const stamps = [...bucketEnds.values()].map((time) => new Date(time * 1000).toISOString());
  const labels = [16, 19].map((end) => stamps.map((stamp) => stamp.slice(11, end)));
  const colsByTime = labels.find((candidate) => new Set(candidate).size === candidate.length) ?? stamps;
  const rows = [...totals.keys()].sort();
  return {
    rows,
    cols: colsByTime,
    values: rows.map((id) => buckets.map((bucket) => {
      const total = totals.get(id)?.get(bucket);
      return total ? total.sum / total.count : null;
    })),
  };
}
