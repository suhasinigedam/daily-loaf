import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { PaymentsService } from './payments.service';

describe('PaymentsService', () => {
  beforeEach(() =>
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    }),
  );

  it('sends only the filters that are set', () => {
    const http = TestBed.inject(HttpTestingController);
    const service = TestBed.inject(PaymentsService);

    service.list({ customerId: null, month: '' }).subscribe();
    expect(http.expectOne('/api/v1/payments').request.params.keys()).toEqual([]);

    service.list({ customerId: 3, month: '2026-12' }).subscribe();
    const req = http.expectOne((r) => r.url === '/api/v1/payments');
    expect(req.request.params.get('customer_id')).toBe('3');
    expect(req.request.params.get('month')).toBe('2026-12');

    service.delete(9).subscribe();
    expect(http.expectOne('/api/v1/payments/9').request.method).toBe('DELETE');
    http.verify();
  });
});
