import { Pipe, PipeTransform } from '@angular/core';
import { formatDateDe } from './dates';
import { formatEur } from './money';

/** {{ 55 | eur }} → "0,55 €". Null (no price yet) shows "–". */
@Pipe({ name: 'eur' })
export class EurPipe implements PipeTransform {
  transform(cents: number | null | undefined): string {
    return cents == null ? '–' : formatEur(cents);
  }
}

/** {{ '2026-11-10' | deDate }} → "10.11.2026". */
@Pipe({ name: 'deDate' })
export class DeDatePipe implements PipeTransform {
  transform(isoDate: string): string {
    return formatDateDe(isoDate);
  }
}
