import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { NonNullableFormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router } from '@angular/router';
import { AuthService } from '../auth/auth.service';
import { HttpErrorResponse } from '@angular/common/http';

@Component({
  selector: 'app-login',
  imports: [ReactiveFormsModule],
  templateUrl: './login.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Login {
  private readonly fb = inject(NonNullableFormBuilder);
  private readonly auth = inject(AuthService);
  private readonly router = inject(Router);

  /** Becomes true after the first click on "Sign in", so errors show even on untouched fields. */
  readonly submitted = signal(false);

  /** Shown when the API call fails, e.g. the backend isn't running. */
  readonly loginError = signal<string | null>(null);

  readonly form = this.fb.group({
    email: ['', [Validators.required, Validators.email]],
    password: ['', [Validators.required]],
  });

  showError(field: 'email' | 'password'): boolean {
    const control = this.form.controls[field];
    return control.invalid && (control.touched || this.submitted());
  }

  submit(): void {
    this.submitted.set(true);
    this.loginError.set(null);
    if (this.form.invalid) {
      return;
    }
    const { email, password } = this.form.getRawValue();
     this.auth.login(email, password).subscribe({
      next: () => this.router.navigate(['/welcome']),
      error: (err: HttpErrorResponse) =>
        this.loginError.set(
          err.status === 401
            ? 'Incorrect email or password.'
            : 'Sign-in failed. Is the backend running?',
        ),
    });
  }
}