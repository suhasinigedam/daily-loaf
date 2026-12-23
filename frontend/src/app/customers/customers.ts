import { Component, inject, signal, linkedSignal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { debounceTime, distinctUntilChanged, startWith, switchMap } from 'rxjs';
import { Customer } from './customer.model';
import { CustomersService } from './customers.service';
import { ConfirmDialog } from '../shared/confirm-dialog';


@Component({
  selector: 'app-customers',
  imports: [ReactiveFormsModule, RouterLink, ConfirmDialog],
  templateUrl: './customers.html',
})
export class Customers {
  private readonly service = inject(CustomersService);

  /** The search box. */
  readonly search = new FormControl('', { nonNullable: true });

  pendingCustomer = signal<Customer | null>(null);

  deactivateCustomer(customer: Customer): void {
    this.pendingCustomer.set(customer);
  }

    confirmDeactivate(customer: Customer): void {
    this.pendingCustomer.set(null);
    this.service.deactivate(customer.id).subscribe((updated) => {
      this.customers.update((list) =>
        list.map((c) => (c.id === updated.id ? updated : c)),
      );
    });
  }

  cancelDeactivate(): void {
    this.pendingCustomer.set(null);
  }
  /** The customers shown, updated whenever the search text changes. */
   /** What the server returned for the current search (read-only). */
  private readonly loaded = toSignal(
    this.search.valueChanges.pipe(
      debounceTime(300),
      startWith(''),
      distinctUntilChanged(),
      switchMap((q) => this.service.list(q)),
    ),
    { initialValue: [] as Customer[] },
  );

  /** The list on screen: follows `loaded`, but we can also change it ourselves. */
  readonly customers = linkedSignal(() => this.loaded());
}