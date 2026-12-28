/** Money is always whole cents (number) in the app. These helpers convert for display and input. */

const EUR = new Intl.NumberFormat('de-DE', { style: 'currency', currency: 'EUR' });

/** 55 → "0,55 €" (German format, normal space before €). */
export function formatEur(cents: number): string {
  return EUR.format(cents / 100).replace(/\u00a0/g, ' ');
}

/**
 * What the user typed → cents, or null if it isn't a valid amount.
 * Accepts "0,45", "0.45", "1.234,56", "2" and an optional "€".
 */
export function parseEuros(text: string): number | null {
  let value = text.replace('€', '').trim();
  if (value.includes(',')) {
    value = value.replace(/\./g, '').replace(',', '.'); // German: dots group thousands
  }
  if (!/^\d+(\.\d{1,2})?$/.test(value)) {
    return null;
  }
  return Math.round(Number(value) * 100);
}

/** 45 → "0,45": the number as a German user would type it, for pre-filling an input. */
export function centsToInput(cents: number): string {
  return (cents / 100).toFixed(2).replace('.', ',');
}
