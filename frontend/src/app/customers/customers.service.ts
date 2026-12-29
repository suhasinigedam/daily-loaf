import { inject, Injectable } from '@angular/core';
import { Customer, CustomerInput, Page } from './customer.model';
import { map, Observable } from 'rxjs';
import { HttpClient, HttpParams } from '@angular/common/http';

@Injectable({ providedIn: 'root' })
export class CustomersService {
  private readonly http = inject(HttpClient);
  private readonly url = '/api/v1/customers';

  /** Customers whose name or phone contains the search text. */
  list(search: string = ''): Observable<Customer[]> {
    // include_inactive: the page shows inactive customers with an "Inactive" tag.
    let params = new HttpParams().set('include_inactive', 'true');
    if (search.trim()) params = params.set('q', search.trim());
    return this.http.get<Page<Customer>>(this.url, { params }).pipe(map((page) => page.items));
  }

  /** Active customers, by name, for choosing who an order is for. */
  active(): Observable<Customer[]> {
    const params = new HttpParams().set('limit', 200);
    return this.http.get<Page<Customer>>(this.url, { params }).pipe(map((page) => page.items));
  }

  /** Everyone who can still pay: active and inactive, but not anonymised. */
  all(): Observable<Customer[]> {
    const params = new HttpParams().set('include_inactive', 'true').set('limit', 200);
    return this.http
      .get<Page<Customer>>(this.url, { params })
      .pipe(map((page) => page.items.filter((c) => !c.anonymised_at)));
  }

  /** Save a new customer in the database. */
  create(input: CustomerInput): Observable<Customer> {
    return this.http.post<Customer>(this.url, input);
  }

  /** Mark a customer as inactive. Returns the updated customer. */
  deactivate(id: number): Observable<Customer> {
    return this.http.post<Customer>(`${this.url}/${id}/deactivate`, {});
  }
}
