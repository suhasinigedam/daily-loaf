import { HttpErrorResponse } from '@angular/common/http';
import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import {
  AbstractControl,
  NonNullableFormBuilder,
  ReactiveFormsModule,
  ValidationErrors,
  Validators,
} from '@angular/forms';
import { todayBerlin, formatDateDe } from '../shared/dates';
import { DeDatePipe, EurPipe } from '../shared/format.pipes';
import { centsToInput, formatEur, parseEuros } from '../shared/money';
import { Product, Rate } from './product.model';
import { ProductsService } from './products.service';

/** Valid when the text is a euro amount above 0, e.g. "0,45". */
function euroAmount(control: AbstractControl<string>): ValidationErrors | null {
  const cents = parseEuros(control.value);
  return cents !== null && cents > 0 ? null : { euroAmount: true };
}

@Component({
  selector: 'app-products',
  imports: [ReactiveFormsModule, EurPipe, DeDatePipe],
  templateUrl: './products.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Products {
  private readonly service = inject(ProductsService);
  private readonly fb = inject(NonNullableFormBuilder);

  readonly today = todayBerlin();
  readonly products = signal<Product[]>([]);
  readonly loadError = signal<string | null>(null);

  /** The product whose "New price" form is open, or null. */
  readonly editingId = signal<number | null>(null);
  readonly history = signal<Rate[]>([]);
  readonly submitted = signal(false);
  readonly saving = signal(false);
  readonly saveError = signal<string | null>(null);
  /** Shown after a save, e.g. "Mini pav: 0,45 € from 10.11.2026". */
  readonly savedMessage = signal<string | null>(null);

  readonly form = this.fb.group({
    price: ['', [Validators.required, euroAmount]],
    from: [this.today, [Validators.required]],
  });

  constructor() {
    this.load();
  }

  load(): void {
    this.service.list().subscribe({
      next: (list) => {
        this.products.set(list);
        this.loadError.set(null);
      },
      error: () => this.loadError.set('Could not load products. Is the backend running?'),
    });
  }

  startEdit(product: Product): void {
    this.editingId.set(product.id);
    this.submitted.set(false);
    this.saveError.set(null);
    this.savedMessage.set(null);
    this.form.reset({
      price: product.price_cents === null ? '' : centsToInput(product.price_cents),
      from: this.today,
    });
    this.history.set([]);
    this.service.rates(product.id).subscribe((rates) => this.history.set(rates));
  }

  cancelEdit(): void {
    this.editingId.set(null);
  }

  showError(field: 'price' | 'from'): boolean {
    const control = this.form.controls[field];
    return control.invalid && (control.touched || this.submitted());
  }

  save(product: Product): void {
    this.submitted.set(true);
    this.saveError.set(null);
    if (this.form.invalid) {
      return;
    }
    const { price, from } = this.form.getRawValue();
    const cents = parseEuros(price)!; // the validator has already checked it
    this.saving.set(true);
    this.service
      .addRate({ product_id: product.id, price_cents: cents, effective_from: from })
      .subscribe({
        next: () => {
          this.saving.set(false);
          this.editingId.set(null);
          this.savedMessage.set(`${product.name}: ${formatEur(cents)} from ${formatDateDe(from)}`);
          this.load(); // the list shows today's price, which only changes if `from` is today
        },
        error: (err: HttpErrorResponse) => {
          this.saving.set(false);
          this.saveError.set(messageFor(err));
        },
      });
  }
}

/** Turn the backend's {"error": {"code": ...}} into a sentence for the user. */
function messageFor(err: HttpErrorResponse): string {
  const code: string | undefined = err.error?.error?.code;
  switch (code) {
    case 'RATE_EXISTS':
      return 'A price already starts on this date. Pick another date.';
    case 'VALIDATION_ERROR':
      return 'Please check the highlighted field.';
    case 'NOT_FOUND':
      return 'This product no longer exists.';
    default:
      return 'Could not save the price. Please try again.';
  }
}
