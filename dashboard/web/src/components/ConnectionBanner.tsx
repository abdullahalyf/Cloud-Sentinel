import { useEffect, useState, type ReactNode } from 'react';
import type { UseQueryResult } from '@tanstack/react-query';
import { WifiOff } from 'lucide-react';
import { ApiError } from '../api/client';
import type { HealthResponse } from '../api/types';

const wakeWindowMs = 60_000;

/** Check readiness before loading dashboard panels so a cold start cannot flash their API errors. */
export function ConnectionBanner({ health, children }: { health: UseQueryResult<HealthResponse>; children: ReactNode }) {
  const [wakeWindow, setWakeWindow] = useState(true);
  const [slowStart, setSlowStart] = useState(false);
  useEffect(() => {
    const starting = window.setTimeout(() => setSlowStart(true), 2000);
    const expired = window.setTimeout(() => setWakeWindow(false), wakeWindowMs);
    return () => {
      window.clearTimeout(starting);
      window.clearTimeout(expired);
    };
  }, []);

  const unavailable = health.error instanceof ApiError && [0, 502, 503, 504].includes(health.error.status);
  const waking = wakeWindow && !health.dataUpdatedAt && (unavailable || (health.isPending && slowStart));
  if (health.isPending || waking) {
    return (
      <div className="connection-status connection-wait" role="status">
        <span className="brand-symbol" aria-hidden="true" />
        {waking ? 'Waking up the demo server (up to ~1 min)…' : 'Connecting to the API…'}
      </div>
    );
  }

  return (
    <>
      {health.isError && (
        <div className="connection-status connection-lost" role="alert" data-testid="connection-lost">
          <WifiOff size={16} strokeWidth={1.5} aria-hidden="true" />
          Connection to the API lost. Retrying…
          {health.error instanceof Error && <span className="connection-detail">{health.error.message}</span>}
        </div>
      )}
      {children}
    </>
  );
}
