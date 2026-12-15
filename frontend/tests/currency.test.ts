import { describe, expect, it } from 'vitest';
import { rialToToman, formatToman } from '../src/utils/currency';

describe('integer Rial/Toman formatting', () => {
  it('converts Rial to Toman without floating point arithmetic', () => {
    expect(rialToToman(12500)).toBe(1250);
    expect(formatToman(12500)).toContain('۱٬۲۵۰');
  });
  it('rejects invalid or non-multiple-of-ten Rial amounts', () => {
    expect(() => rialToToman(12501)).toThrow();
    expect(() => rialToToman(-10)).toThrow();
  });
});
