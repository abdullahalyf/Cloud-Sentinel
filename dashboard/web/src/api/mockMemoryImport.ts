import type { MemoryImportResult } from './types';

const fields = ['agent_id', 'pattern', 'symptoms', 'root_cause', 'fix', 'outcome', 'created_at'];
const importedDocs = new Set<string>();
type ImportError = MemoryImportResult['errors'][number];
type Row = { line: number; value?: unknown; message?: string };

function csvRows(text: string): { rows: { line: number; cells: string[] }[]; error?: ImportError } {
  const rows: { line: number; cells: string[] }[] = [];
  let cells: string[] = [];
  let value = '';
  let line = 1;
  let quoted = false;
  let closed = false;

  function finishCell() {
    cells.push(value);
    value = '';
    closed = false;
  }
  function finishRow() {
    if (value || cells.length || closed) {
      finishCell();
      rows.push({ line, cells });
      cells = [];
    }
  }

  for (let i = 0; i < text.length; i++) {
    const char = text[i];
    if (quoted) {
      if (char === '"' && text[i + 1] === '"') {
        value += '"';
        i++;
      } else if (char === '"') {
        quoted = false;
        closed = true;
      } else {
        value += char;
        if (char === '\n') line++;
      }
    } else if (char === ',') {
      finishCell();
    } else if (char === '\n') {
      finishRow();
      line++;
    } else if (char === '"' && !value && !closed) {
      quoted = true;
    } else if (closed || char === '"') {
      return { rows, error: { line, message: 'Invalid CSV row' } };
    } else {
      value += char;
    }
  }
  if (quoted) return { rows, error: { line, message: 'Unclosed CSV field' } };
  finishRow();
  return { rows };
}

function decodeRows(text: string, format: 'csv' | 'jsonl'): { rows: Row[]; error?: ImportError } {
  if (format === 'jsonl') {
    const rows = text.split('\n').flatMap<Row>((raw, i) => {
      if (!raw.trim()) return [];
      try {
        return [{ line: i + 1, value: JSON.parse(raw) as unknown }];
      } catch {
        return [{ line: i + 1, message: 'Invalid JSON' }];
      }
    });
    return { rows };
  }

  const parsed = csvRows(text);
  const [header, ...data] = parsed.rows;
  if (!header || new Set(header.cells).size !== header.cells.length || !fields.every((field) => header.cells.includes(field))) {
    return { rows: [], error: { line: 1, message: 'CSV header must contain each required column once' } };
  }
  return {
    rows: data.map(({ line, cells }) => cells.length === header.cells.length
      ? { line, value: Object.fromEntries(header.cells.map((field, i) => [field, cells[i]])) }
      : { line, message: 'CSV column count does not match the header' }),
    error: parsed.error,
  };
}

export async function previewMemoryImport(file: File): Promise<MemoryImportResult> {
  const result: MemoryImportResult = { imported: 0, skipped: 0, errors: [], simulated: true };
  const format = file.name.split('.').pop()?.toLowerCase();
  if (format !== 'csv' && format !== 'jsonl') {
    result.errors.push({ line: 0, message: 'Choose CSV or JSONL format' });
    return result;
  }
  if (file.size > 5 * 1024 * 1024) {
    result.errors.push({ line: 0, message: 'File exceeds the 5 MB limit' });
    return result;
  }

  let text: string;
  try {
    text = new TextDecoder('utf-8', { fatal: true }).decode(await file.arrayBuffer());
  } catch {
    result.errors.push({ line: 0, message: 'File must be readable UTF-8' });
    return result;
  }

  const { rows, error } = decodeRows(text.replace(/\r\n?/g, '\n'), format);
  for (const [index, row] of rows.entries()) {
    if (index === 10_000) {
      result.errors.push({ line: row.line, message: 'File exceeds the 10,000 row limit' });
      break;
    }
    if (row.message) {
      result.errors.push({ line: row.line, message: row.message });
      continue;
    }
    const record = row.value && typeof row.value === 'object' ? row.value as Record<string, unknown> : {};
    const values = fields.map((name) => typeof record[name] === 'string' ? (record[name] as string).trim() : '');
    const timestamp = values[fields.indexOf('created_at')];
    const invalid = fields.filter((_, i) => !values[i]);
    if (timestamp && (!/(Z|[+-]\d{2}:\d{2})$/i.test(timestamp) || !Number.isFinite(Date.parse(timestamp)))) {
      invalid.push('created_at');
    }
    if (invalid.length) {
      result.errors.push({ line: row.line, message: `Invalid fields: ${invalid.join(', ')}` });
      continue;
    }
    const identity = JSON.stringify(values);
    if (importedDocs.has(identity)) result.skipped++;
    else {
      importedDocs.add(identity);
      result.imported++;
    }
  }
  if (error) result.errors.push(error);
  return result;
}
