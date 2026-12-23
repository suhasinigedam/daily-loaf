import { inject, Injectable } from "@angular/core";
import { Customer, CustomerInput } from "./customer.model";
import { Observable, of } from "rxjs";
import { HttpClient, HttpParams } from "@angular/common/http";

@Injectable({providedIn: 'root'})
export class CustomersService{
    private readonly http = inject(HttpClient);
    private readonly url = '/api/v1/customers';
   
  /** Customers whose name or phone contains the search text. */
  list(search: string = ''):Observable<Customer[]>{
    const params = search.trim() ? new HttpParams().set('q', search.trim()) : undefined;
    return this.http.get<Customer[]>(this.url, {params});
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