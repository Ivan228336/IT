import { Component, DestroyRef, OnInit, computed, inject, signal } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { RouterLink } from '@angular/router';
import { TablerIconComponent } from '@tabler/icons-angular';

import { ProductCardComponent } from '../product-card-component/product-card-component';
import {
  Paginated,
  ProductCategory,
  ProductShort,
  ProductTag,
} from '../shared/models/product.types';

@Component({
  selector: 'app-feed-component',
  imports: [RouterLink, TablerIconComponent, ProductCardComponent],
  templateUrl: './feed-component.html',
  styleUrl: './feed-component.scss',
})
export class FeedComponent implements OnInit {
  private readonly PAGE_SIZE = 12;
  private readonly DEBOUNCE_MS = 400;

  private http = inject(HttpClient);
  private destroyRef = inject(DestroyRef);

  public search = signal('');
  public categoryId = signal('');
  public tagId = signal('');
  public priceMin = signal('');
  public priceMax = signal('');
  public authorId = signal('');

  public categories = signal<ProductCategory[]>([]);
  public tags = signal<ProductTag[]>([]);
  public products = signal<ProductShort[]>([]);
  public totalItems = signal(0);

  public loading = signal(true);
  public loadingMore = signal(false);
  public error = signal<string | null>(null);
  public filtersOpen = signal(false);

  private filterTimer?: ReturnType<typeof setTimeout>;
  private requestId = 0;

  public hasActiveFilters = computed(
    () =>
      Boolean(this.search().trim()) ||
      Boolean(this.categoryId()) ||
      Boolean(this.tagId()) ||
      Boolean(this.priceMin().trim()) ||
      Boolean(this.priceMax().trim()) ||
      Boolean(this.authorId().trim()),
  );

  public hasMore = computed(() => this.products().length < this.totalItems());

  constructor() {
    this.destroyRef.onDestroy(() => clearTimeout(this.filterTimer));
  }

  ngOnInit(): void {
    this.loadCatalogs();
    this.loadProducts();
  }

  public onSearchFocus(): void {
    this.filtersOpen.set(true);
  }

  public onSearchBlur(event: FocusEvent): void {
    const next = event.relatedTarget as HTMLElement | null;
    if (!next?.closest('.feed-filters')) {
      this.filtersOpen.set(false);
    }
  }

  public onFiltersFocusOut(event: FocusEvent): void {
    const next = event.relatedTarget as HTMLElement | null;
    if (!next?.closest('.feed-filters') && !next?.closest('.feed-header--search')) {
      this.filtersOpen.set(false);
    }
  }

  public onSearchInput(event: Event): void {
    this.search.set((event.target as HTMLInputElement).value);
    this.debounceFilters();
  }

  public onCategoryChange(event: Event): void {
    this.categoryId.set((event.target as HTMLSelectElement).value);
    this.loadProducts();
  }

  public onTagChange(event: Event): void {
    this.tagId.set((event.target as HTMLSelectElement).value);
    this.loadProducts();
  }

  public onPriceMinInput(event: Event): void {
    this.priceMin.set((event.target as HTMLInputElement).value);
    this.debounceFilters();
  }

  public onPriceMaxInput(event: Event): void {
    this.priceMax.set((event.target as HTMLInputElement).value);
    this.debounceFilters();
  }

  public onAuthorIdInput(event: Event): void {
    this.authorId.set((event.target as HTMLInputElement).value);
    this.debounceFilters();
  }

  public resetFilters(): void {
    this.search.set('');
    this.categoryId.set('');
    this.tagId.set('');
    this.priceMin.set('');
    this.priceMax.set('');
    this.authorId.set('');
    this.loadProducts();
  }

  public loadMore(): void {
    if (this.loadingMore() || !this.hasMore()) {
      return;
    }
    this.loadProducts(true);
  }

  private debounceFilters(): void {
    clearTimeout(this.filterTimer);
    this.filterTimer = setTimeout(() => this.loadProducts(), this.DEBOUNCE_MS);
  }

  private loadCatalogs(): void {
    this.http.get<ProductCategory[]>('/api/product/categories/').subscribe({
      next: (categories) => this.categories.set(categories),
      error: () => this.categories.set([]),
    });

    this.http.get<ProductTag[]>('/api/product/tags/').subscribe({
      next: (tags) => this.tags.set(tags),
      error: () => this.tags.set([]),
    });
  }

  private loadProducts(append = false): void {
    if (!append) {
      clearTimeout(this.filterTimer);
    }

    const currentRequestId = ++this.requestId;

    let params = new HttpParams()
      .set('limit', String(this.PAGE_SIZE))
      .set('offset', String(append ? this.products().length : 0));

    const search = this.search().trim();
    if (search) params = params.set('search', search);

    if (this.categoryId()) params = params.set('category_id', this.categoryId());
    if (this.tagId()) params = params.set('tag_id', this.tagId());

    const priceMin = this.priceMin().trim();
    if (priceMin) params = params.set('price_min', priceMin);

    const priceMax = this.priceMax().trim();
    if (priceMax) params = params.set('price_max', priceMax);

    const authorId = this.authorId().trim();
    if (authorId) params = params.set('author_id', authorId);

    if (append) {
      this.loadingMore.set(true);
    } else {
      this.loading.set(true);
    }
    this.error.set(null);

    this.http.get<Paginated<ProductShort>>('/api/product/all/', { params }).subscribe({
      next: ({ items, pagination }) => {
        if (currentRequestId !== this.requestId) return;

        this.products.update((current) => (append ? [...current, ...items] : items));
        this.totalItems.set(pagination.total_items);
        this.loading.set(false);
        this.loadingMore.set(false);
      },
      error: (err) => {
        if (currentRequestId !== this.requestId) return;

        this.error.set('Не удалось загрузить товары: ' + (err.status ?? err.message));
        this.loading.set(false);
        this.loadingMore.set(false);
      },
    });
  }
}
