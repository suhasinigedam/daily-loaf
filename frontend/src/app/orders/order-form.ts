import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  OnInit,
  computed,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  FormControl,
  NonNullableFormBuilder,
  ReactiveFormsModule,
  Validators,
} from '@angular/forms';
import { catchError, distinctUntilChanged, of, startWith, switchMap } from 'rxjs';
import { Customer } from '../customers/customer.model';
import { CustomersService } from '../customers/customers.service';
import { Product } from '../products/product.model';
import { ProductsService } from '../products/products.service';
import { apiError, messageFor } from '../shared/api-error';
import { addDays, todayBerlin } from '../shared/dates';
import { EurPipe } from '../shared/format.pipes';
import { QuantityStepper } from '../shared/quantity-stepper';
import { Order, OrderIn, OrderSource } from './order.model';
import { OrdersService } from './orders.service';

/** Create or edit an order: customer, date, how it came in, and a quantity per product. */
@Component({
  selector: 'app-order-form',
  imports: [ReactiveFormsModule, QuantityStepper, EurPipe],
  templateUrl: './order-form.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class OrderForm implements OnInit {
  /** The order to edit; null for a new order. */
  readonly initial = input<Order | null>(null);
  /** Pre-selected customer for a new order (from ?customer=). */
  readonly customerId = input<number | null>(null);
  /** Delivery date for a new order (from ?date=); default tomorrow. */
  readonly initialDate = input<string | null>(null);
  readonly saved = output<Order>();

  private readonly fb = inject(NonNullableFormBuilder);
  private readonly orders = inject(OrdersService);
  private readonly productsService = inject(ProductsService);
  private readonly customersService = inject(CustomersService);
  private readonly destroyRef = inject(DestroyRef);

  readonly sources: { value: OrderSource; label: string }[] = [
    { value: 'whatsapp', label: 'WhatsApp' },
    { value: 'phone', label: 'Phone' },
    { value: 'other', label: 'Other' },
  ];

  readonly form = this.fb.group({
    customerId: this.fb.control<number | null>(null, Validators.required),
    deliveryDate: [addDays(todayBerlin(), 1), Validators.required],
    source: this.fb.control<OrderSource>('whatsapp'),
    notes: [''],
    /** One control per product code, e.g. { MINI_PAV: 20, MEDIUM_PAV: 10 }. */
    items: this.fb.group<Record<string, FormControl<number>>>({}),
  });

  readonly customers = signal<Customer[]>([]);
  /** Products with their price on the chosen delivery date. */
  readonly products = signal<Product[]>([]);
  /** The current quantities, as a signal, so the total can be a computed(). */
  readonly quantities = signal<Record<string, number>>({});

  readonly submitted = signal(false);
  readonly saving = signal(false);
  readonly formError = signal<string | null>(null);
  readonly dateError = signal<string | null>(null);
  readonly customerError = signal<string | null>(null);
  /** Server errors shown under one product, by product code. */
  readonly itemErrors = signal<Record<string, string>>({});

  /** Recalculated only when products or quantities change, not on every screen update. */
  readonly total = computed(() =>
    this.products().reduce(
      (sum, p) => sum + (this.quantities()[p.code] ?? 0) * (p.price_cents ?? 0),
      0,
    ),
  );

  /** A product without a price on this date is in the order: saving would be refused. */
  readonly blocked = computed(() =>
    this.products().some((p) => p.price_cents === null && (this.quantities()[p.code] ?? 0) > 0),
  );

  /** Product codes in the order they were sent, to map "items.1.quantity" back to a product. */
  private sentCodes: string[] = [];

  ngOnInit(): void {
    const order = this.initial();
    this.form.patchValue(
      {
        customerId: order?.customer_id ?? this.customerId(),
        deliveryDate: order?.delivery_date ?? this.initialDate() ?? this.form.value.deliveryDate,
        source: order?.source ?? 'whatsapp',
        notes: order?.notes ?? '',
      },
      { emitEvent: false },
    );

    this.customersService.active().subscribe({
      next: (list) => {
        // An order's customer may have been deactivated since; keep them in the list.
        if (order && !list.some((c) => c.id === order.customer_id)) {
          list = [...list, { id: order.customer_id, name: order.customer_name } as Customer];
        }
        this.customers.set(list);
      },
      error: (err) => this.customerError.set(messageFor(err)),
    });

    const date = this.form.controls.deliveryDate;
    date.valueChanges
      .pipe(
        startWith(date.value),
        distinctUntilChanged(),
        // switchMap: a newer date cancels the request for the older one.
        switchMap((d) =>
          this.productsService.list(d).pipe(
            catchError((err) => {
              this.formError.set(messageFor(err));
              return of([] as Product[]);
            }),
          ),
        ),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe((list) => {
        this.addControls(list);
        this.products.set(list);
      });

    this.form.controls.items.valueChanges
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe(() => {
        this.quantities.set(this.form.controls.items.getRawValue());
        this.itemErrors.set({});
        this.formError.set(null);
      });
    date.valueChanges
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe(() => this.dateError.set(null));
  }

  /** One stepper per product; existing quantities stay when the date (and prices) change. */
  private addControls(products: Product[]): void {
    const items = this.form.controls.items;
    const start = this.initial()?.items ?? [];
    for (const p of products) {
      if (!items.contains(p.code)) {
        const qty = start.find((i) => i.product_code === p.code)?.quantity ?? 0;
        items.addControl(p.code, this.fb.control(qty), { emitEvent: false });
      }
    }
    this.quantities.set(items.getRawValue());
  }

  showCustomerError(): boolean {
    const c = this.form.controls.customerId;
    return c.invalid && (c.touched || this.submitted());
  }

  save(): void {
    this.submitted.set(true);
    this.formError.set(null);
    this.itemErrors.set({});
    if (this.form.controls.customerId.invalid || this.form.controls.deliveryDate.invalid) {
      return;
    }
    const lines = this.products().filter((p) => (this.quantities()[p.code] ?? 0) > 0);
    if (lines.length === 0) {
      this.formError.set('Add at least one item');
      return;
    }
    if (this.blocked()) {
      return;
    }

    const v = this.form.getRawValue();
    this.sentCodes = lines.map((p) => p.code);
    const body: OrderIn = {
      customer_id: v.customerId!,
      delivery_date: v.deliveryDate,
      source: v.source,
      notes: v.notes.trim() || null,
      items: lines.map((p) => ({ product_id: p.id, quantity: this.quantities()[p.code] })),
    };
    const order = this.initial();
    const request = order ? this.orders.update(order.id, body) : this.orders.create(body);
    this.saving.set(true);
    request.subscribe({
      next: (savedOrder) => {
        this.saving.set(false);
        this.saved.emit(savedOrder);
      },
      error: (err) => {
        this.saving.set(false);
        this.showServerError(err);
      },
    });
  }

  /** Put the server's error next to the field it is about. */
  private showServerError(err: unknown): void {
    const e = apiError(err);
    const itemIndex = e?.field?.match(/^items\.(\d+)\./);
    const code = itemIndex ? this.sentCodes[Number(itemIndex[1])] : undefined;
    if (e && code) {
      this.itemErrors.set({ [code]: e.message });
    } else if (e?.field === 'delivery_date') {
      this.dateError.set(e.message);
    } else if (e?.field === 'customer_id') {
      this.customerError.set(messageFor(err));
    } else {
      this.formError.set(messageFor(err));
    }
  }
}
