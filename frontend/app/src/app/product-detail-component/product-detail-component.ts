import { Component, inject } from '@angular/core';
import { ActivatedRoute } from '@angular/router';

@Component({
  selector: 'app-product-detail-component',
  imports: [],
  templateUrl: './product-detail-component.html',
  styleUrl: './product-detail-component.scss',
})
export class ProductDetailComponent {
  private route = inject(ActivatedRoute);
  public readonly productId = this.route.snapshot.paramMap.get('id');
}
