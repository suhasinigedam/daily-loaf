import { addDays } from './dates';

describe('addDays', () => {
  it('crosses month ends and the summer-time change', () => {
    expect(addDays('2026-10-31', 1)).toBe('2026-11-01');
    expect(addDays('2026-03-28', 2)).toBe('2026-03-30'); // clocks change on 29 March
    expect(addDays('2026-12-31', 1)).toBe('2027-01-01');
  });
});
