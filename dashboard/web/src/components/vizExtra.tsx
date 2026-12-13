import React, { useState } from 'react';
import { TooltipCard, useBoxWidth } from './viz';
import { useMetricTooltip } from './MetricHint';

/** Lollipop chart with a dashed limit line, tick gauge, heatmap, and stage bars. Plain SVG. */

/* ───────── Lollipop ───────── */

export interface LollipopPoint {
  label: string;
  value: number;
}

export function downsample(values: number[], labels: string[], buckets: number): LollipopPoint[] {
  if (values.length <= buckets) return values.map((v, i) => ({ value: v, label: labels[i] ?? '' }));
  const out: LollipopPoint[] = [];
  const size = values.length / buckets;
  for (let b = 0; b < buckets; b++) {
    const from = Math.floor(b * size);
    const to = Math.max(from + 1, Math.floor((b + 1) * size));
    const slice = values.slice(from, to);
    out.push({ value: slice.reduce((s, v) => s + v, 0) / slice.length, label: labels[to - 1] ?? '' });
  }
  return out;
}

interface LollipopProps {
  points: LollipopPoint[];
  limit?: number | null;
  format: (v: number) => string;
  limitLabel?: (v: number) => string;
  height?: number;
  testId?: string;
}


export const Lollipop: React.FC<LollipopProps> = ({ points, limit, format, limitLabel, height = 290, testId }) => {
  const [hover, setHover] = useState<number | null>(null);
  const [boxRef, LW] = useBoxWidth(760);
  if (points.length === 0) return <div ref={boxRef} style={{ height }} />;
  const pad = { l: 46, r: 12, t: 14, b: 30 };
  const innerW = LW - pad.l - pad.r;
  const innerH = height - pad.t - pad.b;
  const base = pad.t + innerH;
  const peak = Math.max(1, limit ?? 0, ...points.map((p) => p.value));
  const step = 10 ** Math.floor(Math.log10(peak / 4));
  const max = Math.ceil((peak * 1.08) / (4 * step)) * 4 * step;
  const yAt = (v: number) => base - (v / max) * innerH;
  const slot = innerW / points.length;
  const xAt = (i: number) => pad.l + slot * i + slot / 2;
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((f) => f * max);
  const last = points.length - 1;
  const labelStride = Math.max(Math.ceil(points.length / 5), Math.ceil(90 / slot));
  const visibleLabels = new Set<number>();
  const seenLabels = new Set<string>();
  for (let i = last; i >= 0; i -= labelStride) {
    const label = points[i].label;
    if (!label || seenLabels.has(label)) continue;
    visibleLabels.add(i);
    seenLabels.add(label);
  }

  return (
    <div ref={boxRef} style={{ position: 'relative' }} data-testid={testId}>
      <svg viewBox={`0 0 ${LW} ${height}`} role="img" aria-label="Samples against the limit" data-y-min={0} data-y-max={max} style={{ width: '100%', height: 'auto', display: 'block' }} onMouseLeave={() => setHover(null)}>
        {ticks.map((t, i) => (
          <g key={i}>
            <line x1={pad.l} x2={LW - pad.r} y1={yAt(t)} y2={yAt(t)} stroke={i === 0 ? 'var(--color-control-border)' : 'var(--color-border)'} />
            <text x={pad.l - 8} y={yAt(t) + 4} textAnchor="end" fontSize="11" fill="var(--color-text-muted)">
              {t === 0 ? '0' : format(t)}
            </text>
          </g>
        ))}
        {limit !== undefined && limit !== null && limit > 0 && (
          <g>
            <line data-testid={testId ? `${testId}-limit` : undefined} x1={pad.l} x2={LW - pad.r} y1={yAt(limit)} y2={yAt(limit)} stroke="var(--chart-alert)" strokeDasharray="5 5" strokeOpacity="0.7" />
            <rect x={LW - pad.r - 42} y={yAt(limit) - 10} width={42} height={20} rx={6} fill="var(--chart-alert)" />
            <text x={LW - pad.r - 21} y={yAt(limit) + 4} textAnchor="middle" fontSize="10.5" fontWeight="700" fill="var(--color-on-error)">
              {(limitLabel ?? format)(limit)}
            </text>
          </g>
        )}
        {points.map((p, i) => {
          const over = limit !== undefined && limit !== null && limit > 0 && p.value > limit;
          const quiet = p.value <= 0;
          const x = xAt(i);
          const y = yAt(p.value);
          const isNow = i === last;
          return (
            <g key={i} onMouseEnter={() => setHover(i)}>
              <rect x={x - slot / 2} y={pad.t} width={slot} height={innerH} fill="transparent" />
              <rect
                className="stem-rise"
                style={{ animationDelay: `${i * 35}ms` }}
                x={x - 2.5}
                y={y}
                width={5}
                height={Math.max(0, base - y)}
                rx={2.5}
                fill={quiet ? 'var(--chart-grey)' : over ? 'var(--chart-alert)' : isNow ? 'var(--chart-grey)' : 'var(--chart-line)'}
              />
              <circle
                data-testid={testId && isNow ? `${testId}-latest` : undefined}
                className="dot-pop"
                style={{ animationDelay: `${300 + i * 35}ms` }}
                cx={x}
                cy={y}
                r={isNow ? 7 : 6}
                fill={isNow ? 'var(--color-surface)' : over ? 'var(--chart-alert)' : 'var(--chart-line)'}
                stroke={isNow ? 'var(--chart-line)' : 'var(--color-surface)'}
                strokeWidth={isNow ? 3 : 2}
              />
              {visibleLabels.has(i) && <text data-axis="time" x={x} y={height - 9} textAnchor="middle" fontSize="11" fontWeight={isNow ? 700 : 500} fill={isNow ? 'var(--color-accent-text)' : 'var(--color-text-muted)'}>
                {p.label}
              </text>}
            </g>
          );
        })}
      </svg>
      {hover !== null && points[hover] && (
        <TooltipCard left={`${(xAt(hover) / LW) * 100}%`} top={8} flip={hover > points.length * 0.6}>
          <div style={{ color: 'var(--color-text-muted)' }}>{points[hover].label}</div>
          <div style={{ fontWeight: 700, fontSize: 15 }}>{format(points[hover].value)}</div>
          {limit ? (
            <div style={{ color: points[hover].value > limit ? 'var(--color-state-killed)' : 'var(--color-state-healthy)' }}>
              {points[hover].value > limit ? 'Above the limit' : 'Within the limit'}
            </div>
          ) : null}
        </TooltipCard>
      )}
    </div>
  );
};

/* ───────── Tick gauge (radial ticks) ───────── */

export const TickGauge: React.FC<{ value: number; center: string; caption?: string; size?: number; label: string }> = ({
  value,
  center,
  caption,
  size = 176,
  label,
}) => {
  const ticks = 48;
  const v = Math.max(0, Math.min(1, value));
  const lit = Math.round(v * ticks);
  const c = size / 2;
  const r1 = size / 2 - 6;
  const r2 = r1 - 16;
  return (
    <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} role="img" aria-label={label}>
      {Array.from({ length: ticks }, (_, i) => {
        const a = (-90 + (i / ticks) * 360) * (Math.PI / 180);
        const on = i < lit;
        return (
          <line
            key={i}
            className="gauge-tick"
            style={{ animationDelay: `${i * 14}ms` }}
            x1={c + r2 * Math.cos(a)}
            y1={c + r2 * Math.sin(a)}
            x2={c + r1 * Math.cos(a)}
            y2={c + r1 * Math.sin(a)}
            stroke={on ? 'var(--chart-line)' : 'var(--color-fill-strong)'}
            strokeWidth={3.2}
            strokeLinecap="round"
          />
        );
      })}
      <text x={c} y={c + 4} textAnchor="middle" fontSize="30" fontWeight="600" letterSpacing="-0.02em" fill="var(--color-text-primary)">
        {center}
      </text>
      {caption && (
        <text x={c} y={c + 24} textAnchor="middle" fontSize="11" fill="var(--color-text-muted)">
          {caption}
        </text>
      )}
    </svg>
  );
};

/* ───────── Heatmap ───────── */

function heatColor(position: number) {
  return `color-mix(in srgb, var(--heatmap-high) ${position * 100}%, var(--heatmap-low))`;
}

const tokenRate = new Intl.NumberFormat('en-US', { maximumFractionDigits: 20 });
const legendRate = new Intl.NumberFormat('en-US', { maximumFractionDigits: 2 });

function HeatCell({ value, row, column, shade }: { value: number | null; row: string; column: string; shade: number }) {
  const reading = value === null ? 'No sample' : `${tokenRate.format(value)} tokens/min`;
  const label = `${row}, ${column} UTC: ${reading}`;
  const { trigger, tooltip } = useMetricTooltip(label);
  return (
    <span
      role="img"
      tabIndex={0}
      aria-label={label}
      className="heatmap-cell"
      data-level={value === null ? undefined : shade}
      style={{ background: value === null ? undefined : heatColor(shade) }}
      {...trigger}
    >
      {tooltip}
    </span>
  );
}

export const Heatmap: React.FC<{
  rows: string[];
  cols: string[];
  values: (number | null)[][];
  testId?: string;
}> = ({ rows, cols, values, testId }) => {
  const visible = values.flat().filter((value): value is number => value !== null);
  const low = Math.min(...visible);
  const high = Math.max(...visible);
  const level = (value: number) => high === low ? 0.5 : (value - low) / (high - low);
  return (
    <div className="heatmap" data-testid={testId}>
      <div className="heatmap-grid" style={{ gridTemplateColumns: `minmax(2.5rem, auto) repeat(${cols.length}, minmax(0, 1fr))` }}>
        <span />
        {cols.map((column) => <span key={column} className="heatmap-time">{column}</span>)}
        {rows.map((row, ri) => (
          <React.Fragment key={row}>
            <span className="heatmap-agent">{row}</span>
            {cols.map((column, ci) => {
              const value = values[ri][ci];
              return <HeatCell key={column} row={row} column={column} value={value} shade={value === null ? 0 : level(value)} />;
            })}
          </React.Fragment>
        ))}
      </div>
      <div className="heatmap-legend">
        <span>Low → high tokens/min</span>
        <span className="heatmap-swatches" aria-hidden="true">
          {[0, 0.25, 0.5, 0.75, 1].map((shade) =>
            <span key={shade} style={{ background: heatColor(high === low ? 0.5 : shade) }} />)}
        </span>
        {visible.length > 0 && <span>{legendRate.format(low)}–{legendRate.format(high)}</span>}
      </div>
    </div>
  );
};

/* ───────── Stage bars ───────── */

export const StageBars: React.FC<{ stages: { label: string; value: number; color: string }[] }> = ({ stages }) => {
  const max = Math.max(1, ...stages.map((s) => s.value));
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      {stages.map((s) => (
        <div key={s.label} style={{ display: 'grid', gridTemplateColumns: '96px 1fr 34px', alignItems: 'center', gap: 14 }}>
          <span style={{ fontSize: 13.5, fontWeight: 600 }}>{s.label}</span>
          <span style={{ height: 8, borderRadius: 'var(--radius-indicator)', background: 'var(--color-fill)', overflow: 'hidden' }}>
            <span className="meter-fill" style={{ display: 'block', height: '100%', width: `${s.value > 0 ? Math.max(4, (s.value / max) * 100) : 0}%`, background: s.color, borderRadius: 'var(--radius-indicator)' }} />
          </span>
          <span style={{ textAlign: 'right', fontWeight: 700 }}>{s.value}</span>
        </div>
      ))}
    </div>
  );
};
