import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { catchError, map, of } from 'rxjs';
import { AuthService } from './auth.service';

/** Pages inside the shell need a signed-in user; otherwise go to /login. */
export const authGuard: CanActivateFn = () => {
  const auth = inject(AuthService);
  const toLogin = inject(Router).createUrlTree(['/login']);
  if (!auth.token()) return toLogin;
  if (auth.user()) return true;
  // A token from earlier in this tab: check it still works (it may have expired).
  return auth.loadMe().pipe(
    map(() => true),
    catchError(() => {
      auth.logout();
      return of(toLogin);
    }),
  );
};
