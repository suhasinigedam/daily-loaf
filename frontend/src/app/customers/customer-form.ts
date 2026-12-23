import { Component, inject, signal } from '@angular/core';
import { NonNullableFormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { CustomersService } from './customers.service';

@Component({
  selector: 'app-customer-form',
  imports: [ReactiveFormsModule, RouterLink],
  templateUrl: './customer-form.html',
})
export class CustomerForm {
  private readonly fb = inject(NonNullableFormBuilder);
  private readonly service = inject(CustomersService);
  private readonly router = inject(Router);

  readonly submitted = signal(false);
  readonly saving = signal(false);

  readonly form = this.fb.group({
    name: ['', [Validators.required, Validators.maxLength(200)]],
    phone: ['', [Validators.maxLength(50)]],
    address: [''],
    notes: [''],
  });

  showError(field: 'name' | 'phone'): boolean {
    const control = this.form.controls[field];
    return control.invalid && (control.touched || this.submitted());
  }

  save(): void {
    this.submitted.set(true);
    const value = this.form.getRawValue();
    if (this.form.invalid || !value.name.trim()) {
      this.form.controls.name.setErrors({ required: true });
      return;
    }
    this.saving.set(true);
    this.service
      .create({
        name: value.name.trim(),
        phone: value.phone.trim() || null,
        address: value.address.trim() || null,
        notes: value.notes.trim() || null,
      })
      .subscribe({
        next: () => this.router.navigate(['/customers']),
        error: () => this.saving.set(false),
      });
  }
}