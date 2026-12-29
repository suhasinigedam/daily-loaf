import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { Payment, PaymentIn } from './payment.model';

@Injectable({ providedIn: 'root' })
export class PaymentsService {
  private readonly http = inject(HttpClient);
  private readonly url = '/api/v1/payments';

  /** Payments, newest first; both filters are optional. */
  list(p: { customerId?: number | null; month?: string }): Observable<Payment[]> {
    let params = new HttpParams();
    if (p.customerId != null) params = params.set('customer_id', p.customerId);
    if (p.month) params = params.set('month', p.month);
    return this.http.get<Payment[]>(this.url, { params });
  }

  create(body: PaymentIn): Observable<Payment> {
    return this.http.post<Payment>(this.url, body);
  }

  /** Refused with PERIOD_LOCKED once the month is billed. */
  delete(id: number): Observable<void> {
    return this.http.delete<void>(`${this.url}/${id}`);
  }
}
