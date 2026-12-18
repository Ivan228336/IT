import { Component, inject, OnInit } from '@angular/core';
import { AuthService } from '../shared/services/auth-service';
import { Router } from '@angular/router';
import { toSignal } from '@angular/core/rxjs-interop';
import { catchError, map, of } from 'rxjs';
import { startWith } from 'rxjs/operators';

@Component({
  selector: 'app-profile-component',
  imports: [],
  templateUrl: './profile-component.html',
  styleUrl: './profile-component.scss',
})
export class ProfileComponent implements OnInit {
  private auth = inject(AuthService);
  private router = inject(Router);

  public userEmail = toSignal(this.auth.me().pipe(
    map(user => user.email),
    catchError(() => of(null))
  ));

  public userUsername = toSignal(this.auth.me().pipe(
    map(user => user.username),
    catchError(() => of(null))
  ));

  public loading = toSignal(this.auth.me().pipe(
    map(() => false),
    startWith(true),
    catchError(() => of(false))
  ));

  public error = toSignal(of<string | null>(null));

  ngOnInit(): void {
    const token = this.auth.token;
    if (!token) {
      this.router.navigate(['/auth/login']);
    }
  }
}
