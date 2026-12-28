/** Calendar dates are Berlin dates, sent to the API as "YYYY-MM-DD". */

const BERLIN_DAY = new Intl.DateTimeFormat('en-CA', {
  timeZone: 'Europe/Berlin',
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
});

/** Today's date in Berlin as "YYYY-MM-DD" (en-CA formats dates in exactly that order). */
export function todayBerlin(now: Date = new Date()): string {
  return BERLIN_DAY.format(now);
}

/** "2026-11-10" → "10.11.2026". */
export function formatDateDe(isoDate: string): string {
  const [year, month, day] = isoDate.split('-');
  return `${day}.${month}.${year}`;
}
