import { HttpClient } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';
import { Observable, switchMap, tap } from 'rxjs';

export interface Me {
  username: string;
}

interface TokenResponse {
  access_token: string;
  token_type: string;
}

const TOKEN_KEY = 'daily-loaf-token';

@Injectable({ providedIn: 'root' })
export class AuthService {
  private readonly http = inject(HttpClient);

  /** The signed-in user, or null. Pages read this to show the name. */
  readonly user = signal<Me | null>(null);

  token(): string | null {
    return sessionStorage.getItem(TOKEN_KEY);
  }

  /** Send email + password to the backend; on success save the token and load the user. */
  login(email: string, password: string): Observable<Me> {
    sessionStorage.removeItem(TOKEN_KEY);
    return this.http
      .post<TokenResponse>('/api/v1/auth/login', { email, password })
      .pipe(
        tap((res) => sessionStorage.setItem(TOKEN_KEY, res.access_token)),
        switchMap(() => this.loadMe()),
      );
  }

  /** Ask the backend who we are. */
  loadMe(): Observable<Me> {
    return this.http.get<Me>('/api/v1/me').pipe(tap((me) => this.user.set(me)));
  }

  logout(): void {
    sessionStorage.removeItem(TOKEN_KEY);
    this.user.set(null);
  }
}