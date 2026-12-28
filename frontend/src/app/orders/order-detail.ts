import {
  ChangeDetectionStrategy,
  Component,
  OnInit,
  inject,
  input,
  numberAttribute,
  signal,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import { messageFor } from '../shared/api-error';
import { ConfirmDialog } from '../shared/confirm-dialog';
import { DeDatePipe, EurPipe } from '../shared/format.pipes';
import { Order, OrderStatus } from './order.model';
import { OrderForm } from './order-form';
import { OrdersService } from './orders.service';
import { NEXT_ACTION, STATUS_CLASS, STATUS_LABEL, canCancel, isEditable } from './status-actions';

const SOURCE_LABEL = { whatsapp: 'WhatsApp', phone: 'Phone', other: 'Other' } as const;

/** One order: read-only view, status actions, and the edit form while it is editable. */
@Component({
  selector: 'app-order-detail',
  imports: [RouterLink, EurPipe, DeDatePipe, OrderForm, ConfirmDialog],
  templateUrl: './order-detail.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class OrderDetail implements OnInit {
  /** From the route /orders/:id, through withComponentInputBinding(). */
  readonly id = input.required({ transform: numberAttribute });

  private readonly service = inject(OrdersService);

  readonly order = signal<Order | null>(null);
  readonly editing = signal(false);
  readonly busy = signal(false);
  readonly error = signal<string | null>(null);
  readonly confirmingCancel = signal(false);

  readonly nextAction = NEXT_ACTION;
  readonly statusLabel = STATUS_LABEL;
  readonly statusClass = STATUS_CLASS;
  readonly sourceLabel = SOURCE_LABEL;
  readonly isEditable = isEditable;
  readonly canCancel = canCancel;

  ngOnInit(): void {
    this.service.get(this.id()).subscribe({
      next: (o) => this.order.set(o),
      error: (err) => this.error.set(messageFor(err)),
    });
  }

  advance(order: Order): void {
    const action = NEXT_ACTION[order.status];
    if (action) this.setStatus(order, action.target);
  }

  cancel(order: Order): void {
    this.confirmingCancel.set(false);
    this.setStatus(order, 'cancelled');
  }

  saved(order: Order): void {
    this.order.set(order);
    this.editing.set(false);
  }

  private setStatus(order: Order, status: OrderStatus): void {
    this.error.set(null);
    this.busy.set(true);
    this.service.changeStatus(order.id, status).subscribe({
      next: (updated) => {
        this.busy.set(false);
        this.editing.set(false);
        this.order.set(updated);
      },
      error: (err) => {
        this.busy.set(false);
        this.error.set(messageFor(err));
      },
    });
  }
}
