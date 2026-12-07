import type { VerdictMemoryMatch } from '../api/types';

export interface HistoricalFix {
  key: string;
  value: string;
  docId: string;
}

/** C3 stores prose. Only a complete, unambiguous one-key update can prefill the editor. */
export function historicalFix(matches: VerdictMemoryMatch[]): HistoricalFix | undefined {
  for (const match of matches) {
    const assignment = match.fix?.trim().match(/^Set memory "([\w.-]+)" to "([^"\r\n]*)"\.?$/i);
    if (!assignment) continue;
    const [, key, value] = assignment;
    if (['__proto__', 'constructor', 'prototype'].includes(key)) continue;
    return { key, value, docId: match.doc_id };
  }
}
