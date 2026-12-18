import { Component, inject, OnInit, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { RouterLink } from '@angular/router';
import { TablerIconComponent } from '@tabler/icons-angular';

import { ProductCardComponent } from '../product-card-component/product-card-component';
import { Paginated, ProductShort } from '../shared/models/product.types';

@Component({
  selector: 'app-feed-component',
  imports: [RouterLink, TablerIconComponent, ProductCardComponent],
  templateUrl: './feed-component.html',
  styleUrl: './feed-component.scss',
})
export class FeedComponent implements OnInit {
  private http = inject(HttpClient);

  public products = signal<ProductShort[]>([]);
  public loading = signal(true);
  public error = signal<string | null>(null);

  ngOnInit(): void {
    this.http.get<Paginated<ProductShort>>('/api/product/all/').subscribe({
      next: ({ items }) => {
        this.products.set(items);
        this.loading.set(false);
      },
      error: (err) => {
        this.error.set('Не удалось загрузить товары: ' + (err.status ?? err.message));
        this.loading.set(false);
      },
    });
  }
}
