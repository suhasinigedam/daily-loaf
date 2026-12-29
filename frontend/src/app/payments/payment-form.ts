import {
  ChangeDetectionStrategy,
  Component,
  effect,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { NonNullableFormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Customer } from '../customers/customer.model';
import { apiError, messageFor } from '../shared/api-error';
import { todayBerlin } from '../shared/dates';
import { parseEuros } from '../shared/money';
import { METHOD_LABEL, Payment, PaymentMethod } from './payment.model';
import { PaymentsService } from './payments.service';

type Field = 'customer' | 'amount' | 'date';

/** Pydantic puts "Value error, " in front of our own messages. */
const clean = (message: string) => message.replace(/^Value error, /, '');

/** Record money a customer paid: who, how much, when and how. */
@Component({
  selector: 'app-payment-form',
  imports: [ReactiveFormsModule],
  templateUrl: './payment-form.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class PaymentForm {
  /** Customers to choose from (the page loads them once for its filter too). */
  readonly customers = input.required<Customer[]>();
  /** Pre-selected customer: the page's customer filter. */
  readonly customerId = input<number | null>(null);
  readonly saved = output<Payment>();

  private readonly fb = inject(NonNullableFormBuilder);
  private readonly payments = inject(PaymentsService);

  readonly today = todayBerlin();
  readonly methods = (Object.keys(METHOD_LABEL) as PaymentMethod[]).map((value) => ({
    value,
    label: METHOD_LABEL[value],
  }));

  readonly form = this.fb.group({
    customerId: this.fb.control<number | null>(null, Validators.required),
    amount: ['', Validators.required],
    paidOn: [this.today, Validators.required],
    method: this.fb.control<PaymentMethod>('cash'),
    note: [''],
  });

  readonly saving = signal(false);
  /** One message per field, from our own checks or from the server. */
  readonly errors = signal<Partial<Record<Field, string>>>({});
  readonly formError = signal<string | null>(null);

  constructor() {
    // Follow the page's customer filter, unless the user has already picked someone here.
    effect(() => {
      const id = this.customerId();
      const control = this.form.controls.customerId;
      if (id != null && !control.dirty) control.setValue(id);
    });
  }

  save(): void {
    this.formError.set(null);
    const v = this.form.getRawValue();
    const cents = parseEuros(v.amount);
    const errors: Partial<Record<Field, string>> = {};
    if (v.customerId == null) errors.customer = 'Choose a customer';
    if (cents === null || cents <= 0) errors.amount = 'Enter an amount like 8,50';
    if (!v.paidOn) errors.date = 'Choose a date';
    this.errors.set(errors);
    if (Object.keys(errors).length) return;

    this.saving.set(true);
    this.payments
      .create({
        customer_id: v.customerId!,
        amount_cents: cents!,
        paid_on: v.paidOn,
        method: v.method,
        note: v.note.trim() || null,
      })
      .subscribe({
        next: (payment) => {
          this.saving.set(false);
          // Keep customer, date and method: several payments are often entered in a row.
          this.form.patchValue({ amount: '', note: '' });
          this.saved.emit(payment);
        },
        error: (err) => {
          this.saving.set(false);
          this.showServerError(err);
        },
      });
  }

  clearError(field: Field): void {
    if (this.errors()[field]) this.errors.update(({ [field]: _, ...rest }) => rest);
  }

  /** Put the server's error under the field it is about. */
  private showServerError(err: unknown): void {
    const e = apiError(err);
    const field: Field | undefined =
      e?.field === 'paid_on'
        ? 'date'
        : e?.field === 'amount_cents'
          ? 'amount'
          : e?.field === 'customer_id'
            ? 'customer'
            : undefined;
    if (e && field) {
      // NOT_FOUND has a technical message; the others say exactly what's wrong.
      const message = e.code === 'NOT_FOUND' ? messageFor(err) : clean(e.message);
      this.errors.set({ [field]: message });
    } else {
      this.formError.set(messageFor(err));
    }
  }
}
