import { HttpErrorResponse } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { render, screen } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { of, throwError } from 'rxjs';
import { vi } from 'vitest';
import { AuthService } from '../auth/auth.service';
import { Login } from './login';

async function setup(loginResult: 'success' | 401 | 0 = 'success') {
  const fakeAuth = {
    login: vi.fn(() =>
      loginResult === 'success'
        ? of({ username: 'asha@example.com' })
        : throwError(() => new HttpErrorResponse({ status: loginResult })),
    ),
  };
  await render(Login, {
    providers: [provideRouter([]), { provide: AuthService, useValue: fakeAuth }],
  });
  const router = TestBed.inject(Router);
  const navigate = vi.spyOn(router, 'navigate').mockResolvedValue(true);
  return { fakeAuth, navigate };
}

async function fillAndSubmit(email: string, password: string) {
  if (email) await userEvent.type(screen.getByLabelText('Email'), email);
  if (password) await userEvent.type(screen.getByLabelText('Password'), password);
  await userEvent.click(screen.getByRole('button', { name: 'Sign in' }));
}

describe('Login page', () => {
  it('shows required errors and does not call the API when empty', async () => {
    const { fakeAuth } = await setup();
    await fillAndSubmit('', '');
    expect(await screen.findByText('Email is required')).toBeTruthy();
    expect(screen.getByText('Password is required')).toBeTruthy();
    expect(fakeAuth.login).not.toHaveBeenCalled();
  });

  it('rejects an invalid email', async () => {
    const { fakeAuth } = await setup();
    await fillAndSubmit('not-an-email', 'secret-password');
    expect(await screen.findByText('Enter a valid email')).toBeTruthy();
    expect(fakeAuth.login).not.toHaveBeenCalled();
  });

  it('logs in and goes to /welcome', async () => {
    const { fakeAuth, navigate } = await setup('success');
    await fillAndSubmit('asha@example.com', 'secret-password');
    expect(fakeAuth.login).toHaveBeenCalledWith('asha@example.com', 'secret-password');
    expect(navigate).toHaveBeenCalledWith(['/welcome']);
  });

  it('shows a clear message for a wrong password', async () => {
    await setup(401);
    await fillAndSubmit('asha@example.com', 'wrong-password');
    expect(await screen.findByText('Incorrect email or password.')).toBeTruthy();
  });

  it('shows a different message when the backend is down', async () => {
    await setup(0);
    await fillAndSubmit('asha@example.com', 'secret-password');
    expect(await screen.findByText('Sign-in failed. Is the backend running?')).toBeTruthy();
  });
});