// An interceptor sits between your code and the network. Every request passes through it, 
// so the token is added in one place instead of in every service, 
// the same job your curl -H did by hand. In React you'd do this with an axios interceptor.

import { HttpInterceptorFn } from "@angular/common/http";
import { inject } from "@angular/core";
import { AuthService } from "./auth.service";

export const authInterceptor: HttpInterceptorFn = (req, next) => {
    const token = inject(AuthService).token();
    if(!token || !req.url.startsWith("/api")){
        return next(req);
    }
    return next(req.clone({ setHeaders: { Authorization: `Bearer ${token}` } }));
};