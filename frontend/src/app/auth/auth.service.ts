import { HttpClient } from "@angular/common/http";
import { Injectable, inject, signal } from "@angular/core";
import { Observable, tap } from "rxjs";

export interface Me{
    username: string;
}

const TOKEN_KEY = "daily-loaf-token";
@Injectable({ providedIn: "root" })
export class AuthService {
    private readonly http = inject(HttpClient);
    readonly user = signal<Me | null>(null);

    token(): string | null {
        return sessionStorage.getItem(TOKEN_KEY);
    }

    login(email: string, password: string): Observable<Me>{
        void password;
        sessionStorage.setItem(TOKEN_KEY, `dev:${email}`);
        return this.loadMe();
    }
    loadMe(): Observable<Me>{
        return this.http.get<Me>('/api/v1/me').pipe(tap((me) => this.user.set(me)))
    }

    logout():void{
        sessionStorage.removeItem(TOKEN_KEY);
        this.user.set(null);
        }
}
