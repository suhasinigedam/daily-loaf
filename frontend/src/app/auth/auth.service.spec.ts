import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { AuthService, Me } from './auth.service';

describe('AuthService', () => {
  let service: AuthService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.resetTestingModule();
    sessionStorage.clear();
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    service = TestBed.inject(AuthService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify()); // fails if a request was made that the test didn't expect

  it('logs in, saves the token, then loads the user', () => {
    let result: Me | undefined;
    service.login('asha@example.com', 'secret-password').subscribe((me) => (result = me));

    const loginReq = http.expectOne('/api/v1/auth/login');
    expect(loginReq.request.method).toBe('POST');
    expect(loginReq.request.body).toEqual({ email: 'asha@example.com', password: 'secret-password' });
    loginReq.flush({ access_token: 'token-123', token_type: 'bearer' });

    expect(service.token()).toBe('token-123');

    http.expectOne('/api/v1/me').flush({ username: 'asha@example.com' });
    expect(result).toEqual({ username: 'asha@example.com' });
    expect(service.user()).toEqual({ username: 'asha@example.com' });
  });

  it('saves no token and skips /me when login fails', () => {
    service.login('asha@example.com', 'wrong').subscribe({ error: () => undefined });

    http
      .expectOne('/api/v1/auth/login')
      .flush({ error: { code: 'UNAUTHORIZED' } }, { status: 401, statusText: 'Unauthorized' });

    expect(service.token()).toBeNull();
    http.expectNone('/api/v1/me');
  });

  it('logout clears the token and the user', () => {
    sessionStorage.setItem('daily-loaf-token', 'token-123');
    service.user.set({ username: 'asha@example.com' });

    service.logout();

    expect(service.token()).toBeNull();
    expect(service.user()).toBeNull();
  });
});