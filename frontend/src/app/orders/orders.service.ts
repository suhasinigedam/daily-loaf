import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { Page } from '../customers/customer.model';
import { Order, OrderFilter, OrderIn, OrderStatus } from './order.model';

@Injectable({ providedIn: 'root' })
export class OrdersService {
  private readonly http = inject(HttpClient);
  private readonly url = '/api/v1/orders';

  /** Orders matching the filter, newest delivery first. Empty filter values are left out. */
  list(f: OrderFilter = {}): Observable<Page<Order>> {
    let params = new HttpParams();
    if (f.dateFrom) params = params.set('date_from', f.dateFrom);
    if (f.dateTo) params = params.set('date_to', f.dateTo);
    for (const s of f.status ?? []) params = params.append('status', s);
    if (f.customerId != null) params = params.set('customer_id', f.customerId);
    return this.http.get<Page<Order>>(this.url, { params });
  }

  get(id: number): Observable<Order> {
    return this.http.get<Order>(`${this.url}/${id}`);
  }

  create(body: OrderIn): Observable<Order> {
    return this.http.post<Order>(this.url, body);
  }

  update(id: number, body: OrderIn): Observable<Order> {
    return this.http.put<Order>(`${this.url}/${id}`, body);
  }

  changeStatus(id: number, status: OrderStatus): Observable<Order> {
    return this.http.post<Order>(`${this.url}/${id}/status`, { status });
  }
}
