import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { SearchParams, SearchResult } from './search.model';

@Injectable({ providedIn: 'root' })
export class SearchService {
  private readonly http = inject(HttpClient);

  search(p: SearchParams): Observable<SearchResult> {
    let params = new HttpParams();
    // Only the filters that are set: an empty "status=" would fail validation.
    for (const [key, value] of Object.entries(p)) {
      if (value) params = params.set(key, value);
    }
    return this.http.get<SearchResult>('/api/v1/search', { params });
  }
}
