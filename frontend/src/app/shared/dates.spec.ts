import { addDays, formatMonth, prevMonth } from './dates';

describe('addDays', () => {
  it('crosses month ends and the summer-time change', () => {
    expect(addDays('2026-10-31', 1)).toBe('2026-11-01');
    expect(addDays('2026-03-28', 2)).toBe('2026-03-30'); // clocks change on 29 March
    expect(addDays('2026-12-31', 1)).toBe('2027-01-01');
  });
});

describe('months', () => {
  it('goes back across the year', () => {
    expect(prevMonth('2026-11')).toBe('2026-10');
    expect(prevMonth('2026-01')).toBe('2025-12');
  });
  it('names a month', () => {
    expect(formatMonth('2026-10')).toBe('October 2026');
  });
});
