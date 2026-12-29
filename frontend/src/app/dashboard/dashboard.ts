import { DOCUMENT } from '@angular/common';
import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { catchError, filter, fromEvent, map, merge, of, scan, switchMap, timer } from 'rxjs';
import { ALL_STATUSES, STATUS_CLASS, STATUS_LABEL } from '../orders/status-actions';
import { messageFor } from '../shared/api-error';
import { DeDatePipe, EurPipe } from '../shared/format.pipes';
import { Dashboard as DashboardData } from './dashboard.model';
import { DashboardService } from './dashboard.service';

export const REFRESH_MS = 60_000;

interface State {
  data: DashboardData | null;
  error: string | null;
  updatedAt: Date | null;
}

const TIME = new Intl.DateTimeFormat('de-DE', {
  hour: '2-digit',
  minute: '2-digit',
  timeZone: 'Europe/Berlin',
});

/** The morning screen: what to bake today, today's orders, and what customers owe. */
@Component({
  selector: 'app-dashboard',
  imports: [RouterLink, DeDatePipe, EurPipe],
  templateUrl: './dashboard.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Dashboard {
  private readonly service = inject(DashboardService);
  private readonly document = inject(DOCUMENT);

  readonly statuses = ALL_STATUSES;
  readonly statusLabel = STATUS_LABEL;
  readonly statusClass = STATUS_CLASS;

  /** Load now, then every minute, and again as soon as the phone screen shows the tab. */
  private readonly refresh$ = merge(
    timer(0, REFRESH_MS),
    fromEvent(this.document, 'visibilitychange'),
  ).pipe(filter(() => !this.document.hidden)); // no requests while nobody is looking

  readonly state = toSignal(
    this.refresh$.pipe(
      // switchMap: a slow request is dropped when the next refresh starts.
      switchMap(() =>
        this.service.get().pipe(
          map((data): Partial<State> => ({ data, error: null, updatedAt: new Date() })),
          catchError((err) => of<Partial<State>>({ error: messageFor(err) })),
        ),
      ),
      // A failed refresh keeps the last good figures on screen, with a warning.
      scan((prev: State, next) => ({ ...prev, ...next }), {
        data: null,
        error: null,
        updatedAt: null,
      }),
    ),
    { initialValue: { data: null, error: null, updatedAt: null } as State },
  );

  time(d: Date): string {
    return TIME.format(d);
  }
}
