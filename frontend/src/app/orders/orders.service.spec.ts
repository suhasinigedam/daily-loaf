import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { OrdersService } from './orders.service';

describe('OrdersService', () => {
  beforeEach(() =>
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    }),
  );

  it('leaves out empty filters and repeats status', () => {
    const http = TestBed.inject(HttpTestingController);
    const service = TestBed.inject(OrdersService);

    service.list({}).subscribe();
    expect(http.expectOne('/api/v1/orders').request.params.keys()).toEqual([]);

    service
      .list({ dateFrom: '2026-11-05', status: ['pending', 'confirmed'], customerId: 3 })
      .subscribe();
    const req = http.expectOne((r) => r.url === '/api/v1/orders');
    expect(req.request.params.get('date_from')).toBe('2026-11-05');
    expect(req.request.params.has('date_to')).toBe(false);
    expect(req.request.params.getAll('status')).toEqual(['pending', 'confirmed']);
    expect(req.request.params.get('customer_id')).toBe('3');
    http.verify();
  });
});
