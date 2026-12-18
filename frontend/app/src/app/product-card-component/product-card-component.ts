import { ChangeDetectionStrategy, Component, Input, signal } from '@angular/core';
import { DecimalPipe } from '@angular/common';
import { RouterLink } from '@angular/router';
import { ProductShort } from '../shared/models/product.types';

@Component({
  selector: 'app-product-card-component',
  imports: [DecimalPipe, RouterLink],
  templateUrl: './product-card-component.html',
  styleUrl: './product-card-component.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ProductCardComponent {
  @Input({ required: true }) product!: ProductShort;

  public imageFailed = signal(false);

  onImageError(): void {
    this.imageFailed.set(true);
  }
}
