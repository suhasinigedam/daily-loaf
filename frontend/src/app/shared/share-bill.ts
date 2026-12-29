import { Statement } from '../bills/statement.model';
import { formatMonth } from './dates';
import { formatEur } from './money';

/** "Hello Asha, here is your Daily Loaf bill for October 2026. Amount due: 8,50 €." */
export function billMessage(s: Statement): string {
  const amount =
    s.closing_cents < 0
      ? `Credit: ${formatEur(-s.closing_cents)}.`
      : `Amount due: ${formatEur(s.closing_cents)}.`;
  return `Hello ${s.customer_name}, here is your Daily Loaf bill for ${formatMonth(s.month)}. ${amount}`;
}

/** A German phone number in the form wa.me wants: "0151 1234567" → "491511234567". */
export function waDigits(phone: string | null): string {
  let digits = (phone ?? '').replace(/\D/g, '');
  if (digits.startsWith('00')) digits = digits.slice(2);
  else if (digits.startsWith('0')) digits = `49${digits.slice(1)}`;
  return digits;
}

export function waLink(s: Statement): string {
  const digits = waDigits(s.customer_phone);
  return `https://wa.me/${digits}?text=${encodeURIComponent(billMessage(s))}`;
}

export function billFile(s: Statement, blob: Blob): File {
  return new File([blob], `daily-loaf-bill-${s.invoice_number}.pdf`, { type: 'application/pdf' });
}

/**
 * - shared: the phone's share sheet was used (WhatsApp is one of its choices).
 * - cancelled: the user closed the share sheet. Not an error.
 * - again: the browser wants a fresh tap (the download took too long); tap again.
 * - downloaded: no file sharing here (desktop): the PDF was saved and the chat opened.
 */
export type ShareOutcome = 'shared' | 'cancelled' | 'again' | 'downloaded';

export async function shareBill(s: Statement, file: File): Promise<ShareOutcome> {
  const text = billMessage(s);
  if (navigator.canShare?.({ files: [file] })) {
    try {
      await navigator.share({ files: [file], text });
      return 'shared';
    } catch (err) {
      const name = (err as { name?: string }).name;
      if (name === 'AbortError') return 'cancelled';
      if (name === 'NotAllowedError') return 'again';
      throw err;
    }
  }
  download(file);
  window.open(waLink(s), '_blank', 'noopener');
  return 'downloaded';
}

/** Save a file through a temporary link: no new tab, so no popup blocker. */
function download(file: File): void {
  const url = URL.createObjectURL(file);
  const a = document.createElement('a');
  a.href = url;
  a.download = file.name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
