import { STATEMENT } from '../bills/testing';
import { billMessage, waDigits, waLink } from './share-bill';

describe('share-bill helpers', () => {
  it('writes the message with the amount due, or the credit', () => {
    expect(billMessage(STATEMENT)).toBe(
      'Hello Asha, here is your Daily Loaf bill for October 2026. Amount due: 8,50 €.',
    );
    expect(billMessage({ ...STATEMENT, closing_cents: -150 })).toContain('Credit: 1,50 €.');
  });

  it('turns German phone numbers into wa.me digits', () => {
    expect(waDigits('0151 1234567')).toBe('491511234567');
    expect(waDigits('+49 151 1234567')).toBe('491511234567');
    expect(waDigits('0049 151 1234567')).toBe('491511234567');
    expect(waDigits(null)).toBe('');
  });

  it('builds the chat link, with an empty number when there is no phone', () => {
    expect(waLink(STATEMENT)).toMatch(/^https:\/\/wa\.me\/491511234567\?text=Hello%20Asha/);
    expect(waLink({ ...STATEMENT, customer_phone: null })).toMatch(/^https:\/\/wa\.me\/\?text=/);
  });
});
