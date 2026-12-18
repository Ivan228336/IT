import { HttpHandlerFn, HttpInterceptorFn, HttpRequest } from '@angular/common/http';
import { inject } from '@angular/core';
import { Router } from '@angular/router';
import { catchError, Observable, of, switchMap, throwError } from 'rxjs';
import { AuthService } from '../services/auth-service';

/** Путь ручки обновления пары токенов — на неё токен не навешиваем и её 401 не обрабатываем. */
const REFRESH_PATH = '/api/auth/update_tokens';

/** Один «в полёте» refresh на все параллельные запросы, чтобы не обновлять токен N раз. */
let refreshInFlight: Observable<{ access: string; refresh: string }> | null = null;

function isRefreshRequest(req: HttpRequest<unknown>): boolean {
  return req.method === 'POST' && req.url.endsWith(REFRESH_PATH);
}

export const authInterceptor: HttpInterceptorFn = (req: HttpRequest<unknown>, next: HttpHandlerFn) => {
  const auth = inject(AuthService);
  const router = inject(Router);
  const token = auth.token;

  // Навешиваем Bearer-токен на все запросы, кроме самой ручки refresh.
  const cloned = token && !isRefreshRequest(req)
    ? req.clone({ setHeaders: { Authorization: `Bearer ${token}` } })
    : req;

  return next(cloned).pipe(
    catchError((err) => {
      // Обновляем только на 401 и не для refresh-ручки.
      if (err.status !== 401 || isRefreshRequest(req)) {
        return throwError(() => err);
      }

      if (refreshInFlight) {
        return refreshInFlight.pipe(
          switchMap(({ access }) => next(req.clone({ setHeaders: { Authorization: `Bearer ${access}` } }))),
          catchError(() => throwError(() => err)),
        );
      }

      refreshInFlight = auth.refreshTokens().pipe(
        switchMap((tokens) => {
          refreshInFlight = null;
          if (!tokens?.access) {
            return throwError(() => new Error('Empty access token from refresh endpoint'));
          }
          return of({ access: tokens.access, refresh: tokens.refresh ?? '' });
        }),
        catchError((refreshErr) => {
          refreshInFlight = null;
          auth.clear();
          router.navigate(['/auth/login']);
          return throwError(() => refreshErr);
        }),
      );

      return refreshInFlight.pipe(
        switchMap(({ access }) => next(req.clone({ setHeaders: { Authorization: `Bearer ${access}` } }))),
        catchError(() => throwError(() => err)),
      );
    }),
  );
};
