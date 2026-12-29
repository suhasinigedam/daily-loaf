import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import {
  ActivatedRouteSnapshot,
  RouterStateSnapshot,
  UrlTree,
  provideRouter,
} from '@angular/router';
import { Observable, firstValueFrom, isObservable, of, throwError } from 'rxjs';
import { authGuard } from './auth.guard';
import { AuthService, Me } from './auth.service';

function run(auth: Partial<AuthService>) {
  TestBed.configureTestingModule({
    providers: [provideRouter([]), { provide: AuthService, useValue: auth }],
  });
  const result = TestBed.runInInjectionContext(() =>
    authGuard({} as ActivatedRouteSnapshot, {} as RouterStateSnapshot),
  );
  return isObservable(result)
    ? firstValueFrom(result as Observable<boolean | UrlTree>)
    : Promise.resolve(result);
}

const loginUrl = (r: unknown) => (r instanceof UrlTree ? r.toString() : r);

describe('authGuard', () => {
  it('sends you to login without a token', async () => {
    expect(loginUrl(await run({ token: () => null }))).toBe('/login');
  });

  it('lets a signed-in user through without asking the server', async () => {
    const loadMe = vi.fn();
    const result = await run({
      token: () => 't',
      user: signal<Me | null>({ username: 'admin' }),
      loadMe,
    });
    expect(result).toBe(true);
    expect(loadMe).not.toHaveBeenCalled();
  });

  it('checks a saved token after a reload', async () => {
    const result = await run({
      token: () => 't',
      user: signal<Me | null>(null),
      loadMe: () => of({ username: 'admin' }),
    });
    expect(result).toBe(true);
  });

  it('an expired token signs out and goes to login', async () => {
    const logout = vi.fn();
    const result = await run({
      token: () => 't',
      user: signal<Me | null>(null),
      loadMe: () => throwError(() => new Error('401')),
      logout,
    });
    expect(loginUrl(result)).toBe('/login');
    expect(logout).toHaveBeenCalled();
  });
});
