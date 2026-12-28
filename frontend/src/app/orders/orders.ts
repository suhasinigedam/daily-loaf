import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed, toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { catchError, map, of, switchMap, tap } from 'rxjs';
import { messageFor } from '../shared/api-error';
import { ConfirmDialog } from '../shared/confirm-dialog';
import { addDays, todayBerlin } from '../shared/dates';
import { DeDatePipe, EurPipe } from '../shared/format.pipes';
import { Order, OrderStatus } from './order.model';
import { OrdersService } from './orders.service';
import {
  ALL_STATUSES,
  NEXT_ACTION,
  STATUS_CLASS,
  STATUS_LABEL,
  canCancel,
  isEditable,
  itemSummary,
} from './status-actions';

/** The orders for one day, with filters kept in the URL (so a refresh or a shared link keeps them). */
@Component({
  selector: 'app-orders',
  imports: [RouterLink, EurPipe, DeDatePipe, ConfirmDialog],
  templateUrl: './orders.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Orders {
  private readonly service = inject(OrdersService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);

  readonly today = todayBerlin();
  readonly tomorrow = addDays(this.today, 1);
  readonly allStatuses = ALL_STATUSES;
  readonly statusLabel = STATUS_LABEL;
  readonly statusClass = STATUS_CLASS;
  readonly nextAction = NEXT_ACTION;
  readonly isEditable = isEditable;
  readonly canCancel = canCancel;
  readonly itemSummary = itemSummary;

  private readonly params = toSignal(this.route.queryParamMap);
  readonly date = computed(() => this.params()?.get('date') || this.today);
  readonly statuses = computed(() => (this.params()?.getAll('status') ?? []) as OrderStatus[]);

  readonly orders = signal<Order[]>([]);
  readonly loading = signal(true);
  readonly loadError = signal<string | null>(null);
  readonly actionError = signal<string | null>(null);
  readonly busyId = signal<number | null>(null);
  readonly pendingCancel = signal<Order | null>(null);

  readonly dayTotal = computed(() =>
    this.orders()
      .filter((o) => o.status !== 'cancelled')
      .reduce((sum, o) => sum + o.total_cents, 0),
  );

  constructor() {
    this.route.queryParamMap
      .pipe(
        map((p) => ({
          date: p.get('date') || this.today,
          status: p.getAll('status') as OrderStatus[],
        })),
        tap(() => this.loading.set(true)),
        switchMap((f) =>
          this.service.list({ dateFrom: f.date, dateTo: f.date, status: f.status }).pipe(
            map((page) => page.items),
            catchError((err) => {
              this.loadError.set(messageFor(err));
              return of(null);
            }),
          ),
        ),
        takeUntilDestroyed(),
      )
      .subscribe((items) => {
        this.loading.set(false);
        if (items) {
          this.orders.set(items);
          this.loadError.set(null);
        }
      });
  }

  setDate(date: string): void {
    if (date) this.navigate({ date });
  }

  toggleStatus(status: OrderStatus): void {
    const current = this.statuses();
    const next = current.includes(status)
      ? current.filter((s) => s !== status)
      : [...current, status];
    this.navigate({ status: next.length ? next : null });
  }

  private navigate(queryParams: Record<string, string | string[] | null>): void {
    this.router.navigate([], { queryParams, queryParamsHandling: 'merge' });
  }

  advance(order: Order): void {
    const action = NEXT_ACTION[order.status];
    if (action) this.setStatus(order, action.target);
  }

  confirmCancel(order: Order): void {
    this.pendingCancel.set(null);
    this.setStatus(order, 'cancelled');
  }

  private setStatus(order: Order, status: OrderStatus): void {
    this.actionError.set(null);
    this.busyId.set(order.id);
    this.service.changeStatus(order.id, status).subscribe({
      next: (updated) => {
        this.busyId.set(null);
        this.orders.update((list) => list.map((o) => (o.id === updated.id ? updated : o)));
      },
      error: (err) => {
        this.busyId.set(null);
        this.actionError.set(`${order.customer_name}: ${messageFor(err)}`);
      },
    });
  }
}
