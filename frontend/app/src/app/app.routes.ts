import { Routes } from '@angular/router';
import { NotFound } from './not-found/not-found';
import { VerifyComponent } from './verify-component/verify-component';
import { ProfileComponent } from './profile-component/profile-component';
import { FeedComponent } from './feed-component/feed-component';
import { ProductDetailComponent } from './product-detail-component/product-detail-component';

export const routes: Routes = [
  { path: '', component: FeedComponent },
  { path: 'verify', component: VerifyComponent },
  { path: 'profile', component: ProfileComponent },
  { path: 'product/:id', component: ProductDetailComponent },
  {
    path: 'auth',
    loadChildren: () => import('./auth/auth.routes').then((m) => m.authRoutes),
  },
  {
    path: '**',
    component: NotFound,
  },
];
