import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { Product, Rate, RateInput } from './product.model';

@Injectable({ providedIn: 'root' })
export class ProductsService {
  private readonly http = inject(HttpClient);

  /** Active products with their price on `on` ("YYYY-MM-DD"); the backend defaults to today. */
  list(on?: string): Observable<Product[]> {
    const params = on ? new HttpParams().set('on', on) : undefined;
    return this.http.get<Product[]>('/api/v1/products', { params });
  }

  /** Every price of one product, newest first. */
  rates(productId: number): Observable<Rate[]> {
    return this.http.get<Rate[]>(`/api/v1/products/${productId}/rates`);
  }

  /** Add a new price from a date. Old prices stay, so past orders keep what they cost. */
  addRate(input: RateInput): Observable<Rate> {
    return this.http.post<Rate>('/api/v1/rates', input);
  }
}
