import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed, toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import {
  Subject,
  catchError,
  combineLatest,
  forkJoin,
  map,
  of,
  startWith,
  switchMap,
  tap,
} from 'rxjs';
import { Statement } from '../bills/statement.model';
import { StatementsService } from '../bills/statements.service';
import { Customer } from '../customers/customer.model';
import { CustomersService } from '../customers/customers.service';
import { messageFor } from '../shared/api-error';
import { ConfirmDialog } from '../shared/confirm-dialog';
import { currentMonth, formatMonth } from '../shared/dates';
import { DeDatePipe, EurPipe } from '../shared/format.pipes';
import { formatEur } from '../shared/money';
import { METHOD_LABEL, Payment } from './payment.model';
import { PaymentForm } from './payment-form';
import { PaymentsService } from './payments.service';

interface Filters {
  month: string;
  customerId: number | null;
}

/** Record payments, see the month's payments, and each customer's balance for the month. */
@Component({
  selector: 'app-payments',
  imports: [PaymentForm, ConfirmDialog, EurPipe, DeDatePipe, RouterLink],
  templateUrl: './payments.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Payments {
  private readonly payments = inject(PaymentsService);
  private readonly statementsService = inject(StatementsService);
  private readonly customersService = inject(CustomersService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);

  readonly thisMonth = currentMonth();
  readonly methodLabel = METHOD_LABEL;

  /** The filters live in the URL, so a reload or a shared link shows the same view. */
  private readonly filters$ = this.route.queryParamMap.pipe(
    map((p): Filters => ({
      month: p.get('month') || this.thisMonth,
      customerId: Number(p.get('customer')) || null,
    })),
  );
  private readonly filters = toSignal(this.filters$, {
    initialValue: { month: this.thisMonth, customerId: null } as Filters,
  });
  readonly month = computed(() => this.filters().month);
  readonly customerId = computed(() => this.filters().customerId);
  readonly monthName = computed(() => formatMonth(this.month()));

  /** next() after any change: the lists below are fetched again. */
  private readonly refresh$ = new Subject<void>();

  readonly customers = signal<Customer[]>([]);
  readonly list = signal<Payment[]>([]);
  readonly statements = signal<Statement[]>([]);
  readonly loading = signal(true);
  readonly alert = signal<string | null>(null);
  readonly notice = signal<string | null>(null);
  readonly pendingDelete = signal<Payment | null>(null);

  readonly received = computed(() => this.list().reduce((sum, p) => sum + p.amount_cents, 0));
  readonly hasDrafts = computed(() => this.statements().some((s) => s.status === 'draft'));

  constructor() {
    this.customersService.all().subscribe({
      next: (list) => this.customers.set(list),
      error: (err) => this.alert.set(messageFor(err)),
    });

    combineLatest([this.filters$, this.refresh$.pipe(startWith(undefined))])
      .pipe(
        tap(() => this.loading.set(true)),
        // switchMap: a newer filter (or refresh) cancels the older requests.
        switchMap(([f]) =>
          forkJoin({
            payments: this.payments.list({ month: f.month, customerId: f.customerId }),
            statements: this.statementsService.list({
              month: f.month,
              customerId: f.customerId ?? undefined,
            }),
          }).pipe(
            catchError((err) => {
              this.alert.set(messageFor(err));
              return of({ payments: [] as Payment[], statements: [] as Statement[] });
            }),
          ),
        ),
        takeUntilDestroyed(),
      )
      .subscribe(({ payments, statements }) => {
        this.loading.set(false);
        this.list.set(payments);
        this.statements.set(statements);
      });
  }

  setFilter(change: { month?: string; customer?: string }): void {
    if (change.month === '') return; // the month picker was cleared
    this.alert.set(null);
    this.notice.set(null);
    this.router.navigate([], {
      queryParams: { ...change, ...(change.customer === '' ? { customer: null } : {}) },
      queryParamsHandling: 'merge',
    });
  }

  onSaved(payment: Payment): void {
    this.alert.set(null);
    const where = payment.paid_on.startsWith(this.month()) ? '' : ` (paid in another month)`;
    this.notice.set(
      `Recorded ${formatEur(payment.amount_cents)} from ${payment.customer_name}${where}.`,
    );
    this.refresh$.next();
  }

  confirmDelete(): void {
    const payment = this.pendingDelete();
    this.pendingDelete.set(null);
    if (!payment) return;
    this.alert.set(null);
    this.notice.set(null);
    this.payments.delete(payment.id).subscribe({
      next: () => {
        this.notice.set(`Deleted the payment from ${payment.customer_name}.`);
        this.refresh$.next();
      },
      error: (err) => this.alert.set(messageFor(err)),
    });
  }

  deleteLabel(p: Payment): string {
    return `Delete payment of ${formatEur(p.amount_cents)} from ${p.customer_name}`;
  }
}
