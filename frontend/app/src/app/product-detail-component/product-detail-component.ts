import { Component, inject, OnInit, signal } from '@angular/core';
import { DatePipe, DecimalPipe } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import { ActivatedRoute, RouterLink } from '@angular/router';

import { ProductFull } from '../shared/models/product.types';

@Component({
  selector: 'app-product-detail-component',
  imports: [DatePipe, DecimalPipe, RouterLink],
  templateUrl: './product-detail-component.html',
  styleUrl: './product-detail-component.scss',
})
export class ProductDetailComponent implements OnInit {
  private http = inject(HttpClient);
  private route = inject(ActivatedRoute);

  public product = signal<ProductFull | null>(null);
  public loading = signal(true);
  public error = signal<string | null>(null);
  public purchaseMessage = signal<string | null>(null);
  public imageFailed = signal(false);

  ngOnInit(): void {
    const id = this.route.snapshot.paramMap.get('id');
    if (!id) {
      this.error.set('Товар не найден');
      this.loading.set(false);
      return;
    }

    this.http.get<ProductFull>(`/api/product/id/${id}/`).subscribe({
      next: (product) => {
        this.product.set(product);
        this.loading.set(false);
      },
      error: (err) => {
        this.error.set(
          err.status === 404
            ? 'Товар не найден'
            : 'Не удалось загрузить товар: ' + (err.status ?? err.message),
        );
        this.loading.set(false);
      },
    });
  }

  onBuy(): void {
    this.purchaseMessage.set('Покупка пока недоступна — функционал в разработке.');
  }

  onImageError(): void {
    this.imageFailed.set(true);
  }
}
