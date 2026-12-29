import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, map } from 'rxjs';
import { Statement } from './statement.model';

@Injectable({ providedIn: 'root' })
export class StatementsService {
  private readonly http = inject(HttpClient);
  private readonly url = '/api/v1/statements';

  list(p: { month: string; customerId?: number }): Observable<Statement[]> {
    let params = new HttpParams().set('month', p.month);
    if (p.customerId != null) params = params.set('customer_id', p.customerId);
    return this.http.get<Statement[]>(this.url, { params });
  }

  /** Build (or rebuild) the draft bills for a month. Returns all bills of that month. */
  generate(month: string): Observable<Statement[]> {
    return this.http.post<Statement[]>(`${this.url}/generate`, { month });
  }

  /** Final: creates the PDF and locks the month for that customer. */
  issue(id: number): Observable<Statement> {
    return this.http.post<Statement>(`${this.url}/${id}/issue`, {});
  }

  /** A download link that works for 5 minutes. */
  pdfUrl(id: number): Observable<string> {
    return this.http.get<{ url: string }>(`${this.url}/${id}/pdf`).pipe(map((r) => r.url));
  }

  /** The PDF file itself, to attach when sharing. */
  pdfFile(id: number): Observable<Blob> {
    return this.http.get(`${this.url}/${id}/pdf/file`, { responseType: 'blob' });
  }
}
