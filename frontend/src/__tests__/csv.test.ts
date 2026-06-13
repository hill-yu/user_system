import { describe, expect, it } from 'vitest';
import { buildCsv } from '../lib/csv';

describe('csv export utilities', () => {
  it('builds csv with headers, escaped cells, and blank null values', () => {
    const csv = buildCsv(
      [
        { header: 'Name', value: (row) => row.name },
        { header: 'Revenue', value: (row) => row.revenue },
        { header: 'Note', value: (row) => row.note },
      ],
      [
        { name: 'Alpha, Inc.', revenue: '12.50', note: 'line "one"' },
        { name: 'Beta', revenue: null, note: undefined },
      ],
    );

    expect(csv).toBe('Name,Revenue,Note\r\n"Alpha, Inc.",12.50,"line ""one"""\r\nBeta,,');
  });
});
