import { ChangeDetectionStrategy, Component, inject, input, numberAttribute } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { Order } from './order.model';
import { OrderForm } from './order-form';

/** /orders/new?customer=3&date=2026-11-05 — both optional. */
@Component({
  selector: 'app-new-order',
  imports: [OrderForm, RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="mx-auto max-w-xl p-4 md:p-8">
      <a routerLink="/orders" class="text-sm text-amber-800 underline">← Orders</a>
      <h1 class="mt-2 mb-4 text-2xl font-bold text-amber-900">New order</h1>
      <app-order-form
        [customerId]="customer() ?? null"
        [initialDate]="date() ?? null"
        (saved)="done($event)"
      />
    </div>
  `,
})
export class NewOrder {
  // Filled from the query string by withComponentInputBinding().
  readonly customer = input(undefined, {
    transform: (v: unknown) => (v == null ? undefined : numberAttribute(v)),
  });
  readonly date = input<string | undefined>(undefined);

  private readonly router = inject(Router);

  done(order: Order): void {
    this.router.navigate(['/orders'], { queryParams: { date: order.delivery_date } });
  }
}
