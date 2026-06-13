import { describe, expect, it } from 'vitest';
import { formatNumber, formatRevenue, formatEcpm } from '../lib/format';

describe('format utilities', () => {
  it('formats revenue strings to two decimals', () => {
    expect(formatRevenue('100.500000')).toBe('100.50');
    expect(formatRevenue('0')).toBe('0.00');
  });

  it('formats numbers with thousands separators', () => {
    expect(formatNumber(1500)).toBe('1,500');
    expect(formatNumber(0)).toBe('0');
  });

  it('returns -- for NaN revenue', () => {
    expect(formatRevenue('not-a-number')).toBe('--');
  });
});