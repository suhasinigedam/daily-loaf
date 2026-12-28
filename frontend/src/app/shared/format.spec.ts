import { formatDateDe, todayBerlin } from './dates';
import { centsToInput, formatEur, parseEuros } from './money';

describe('formatEur', () => {
  it.each([
    [55, '0,55 €'],
    [123456, '1.234,56 €'],
    [-500, '-5,00 €'],
    [0, '0,00 €'],
  ])('%i cents → %s', (cents, text) => {
    expect(formatEur(cents)).toBe(text);
  });
});

describe('parseEuros', () => {
  it.each([
    ['0,45', 45],
    ['0.45', 45],
    ['2', 200],
    ['1.234,56', 123456],
    [' 0,5 € ', 50],
  ])('"%s" → %i cents', (text, cents) => {
    expect(parseEuros(text)).toBe(cents);
  });

  it.each(['', 'abc', '0,456', '-1', '1,2,3'])('rejects "%s"', (text) => {
    expect(parseEuros(text)).toBeNull();
  });
});

describe('centsToInput', () => {
  it('formats for a German input field', () => {
    expect(centsToInput(45)).toBe('0,45');
  });
});

describe('dates', () => {
  it('uses Berlin, not UTC, just after midnight', () => {
    // 23:30 UTC on 3 Nov is 00:30 on 4 Nov in Berlin (Review Focus 1).
    expect(todayBerlin(new Date('2026-11-03T23:30:00Z'))).toBe('2026-11-04');
  });

  it('shows dates the German way', () => {
    expect(formatDateDe('2026-11-10')).toBe('10.11.2026');
  });
});
