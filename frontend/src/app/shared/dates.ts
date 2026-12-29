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

/** "2026-11-10" plus n days → "YYYY-MM-DD". Works in UTC, so summer time can't skip a day. */
export function addDays(isoDate: string, days: number): string {
  const d = new Date(`${isoDate}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

/** The current month in Berlin as "YYYY-MM". */
export function currentMonth(now: Date = new Date()): string {
  return todayBerlin(now).slice(0, 7);
}

/** "2026-01" → "2025-12". */
export function prevMonth(month: string): string {
  const [y, m] = month.split('-').map(Number);
  return m === 1 ? `${y - 1}-12` : `${y}-${String(m - 1).padStart(2, '0')}`;
}

const MONTH_NAME = new Intl.DateTimeFormat('en-GB', {
  month: 'long',
  year: 'numeric',
  timeZone: 'UTC',
});

/** "2026-10" → "October 2026". */
export function formatMonth(month: string): string {
  return MONTH_NAME.format(new Date(`${month}-01T00:00:00Z`));
}
