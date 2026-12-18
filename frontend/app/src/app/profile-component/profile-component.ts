import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { DatePipe, DecimalPipe } from '@angular/common';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Router, RouterLink } from '@angular/router';

import { AuthService } from '../shared/services/auth-service';
import {
  Paginated,
  ProductCategory,
  ProductFull,
  ProductTag,
} from '../shared/models/product.types';

@Component({
  selector: 'app-profile-component',
  imports: [DatePipe, DecimalPipe, RouterLink],
  templateUrl: './profile-component.html',
  styleUrl: './profile-component.scss',
})
export class ProfileComponent implements OnInit {
  private readonly PAGE_SIZE = 12;

  private auth = inject(AuthService);
  private http = inject(HttpClient);
  private router = inject(Router);

  public userEmail = signal<string | null>(null);
  public userUsername = signal<string | null>(null);
  public loadingProfile = signal(true);
  public profileError = signal<string | null>(null);

  public statusLabels: Record<string, string> = {
    PENDING: 'На модерации',
    APPROVED: 'Одобрено',
    REJECTED: 'Отклонено',
    DRAFT: 'Черновик',
  };
  public statusFilter = signal('');

  public products = signal<ProductFull[]>([]);
  public totalItems = signal(0);
  public productsLoading = signal(true);
  public productsLoadingMore = signal(false);
  public productsError = signal<string | null>(null);

  public categories = signal<ProductCategory[]>([]);
  public tags = signal<ProductTag[]>([]);

  public showCreateForm = signal(false);
  public creating = signal(false);
  public createError = signal<string | null>(null);
  public createSuccess = signal<string | null>(null);

  public title = signal('');
  public description = signal('');
  public price = signal('');
  public categoryId = signal('');
  public selectedTagIds = signal<number[]>([]);
  public selectedFile = signal<File | null>(null);

  public canCreate = computed(
    () =>
      Boolean(this.title().trim()) &&
      Boolean(this.description().trim()) &&
      Number(this.price()) > 0 &&
      Boolean(this.categoryId()) &&
      Boolean(this.selectedFile()),
  );

  public hasMoreProducts = computed(() => this.products().length < this.totalItems());

  private productsRequestId = 0;

  ngOnInit(): void {
    if (!this.auth.token) {
      this.router.navigate(['/auth/login']);
      return;
    }

    this.loadProfile();
    this.loadCatalogs();
    this.loadMyProducts();
  }

  public toggleCreateForm(): void {
    this.createError.set(null);
    this.createSuccess.set(null);
    this.showCreateForm.update((open) => !open);
  }

  public onTitleInput(event: Event): void {
    this.title.set((event.target as HTMLInputElement).value);
  }

  public onDescriptionInput(event: Event): void {
    this.description.set((event.target as HTMLTextAreaElement).value);
  }

  public onPriceInput(event: Event): void {
    this.price.set((event.target as HTMLInputElement).value);
  }

  public onCategoryChange(event: Event): void {
    this.categoryId.set((event.target as HTMLSelectElement).value);
  }

  public onTagToggle(tagId: number, event: Event): void {
    const checked = (event.target as HTMLInputElement).checked;
    this.selectedTagIds.update((ids) =>
      checked ? [...ids, tagId] : ids.filter((id) => id !== tagId),
    );
  }

  public onFileChange(event: Event): void {
    const input = event.target as HTMLInputElement;
    this.selectedFile.set(input.files?.[0] ?? null);
  }

  public onStatusChange(event: Event): void {
    this.statusFilter.set((event.target as HTMLSelectElement).value);
    this.loadMyProducts();
  }

  public loadMoreProducts(): void {
    if (this.productsLoadingMore() || !this.hasMoreProducts()) {
      return;
    }
    this.loadMyProducts(true);
  }

  public onCreateProduct(event: Event): void {
    event.preventDefault();
    if (this.creating()) {
      return;
    }
    if (!this.canCreate()) {
      this.createSuccess.set(null);
      this.createError.set(
        this.selectedFile()
          ? 'Заполните все обязательные поля'
          : 'Прикрепите файл продукта',
      );
      return;
    }

    const formData = new FormData();
    formData.append('title', this.title().trim());
    formData.append('description', this.description().trim());
    formData.append('price', this.price().trim());
    formData.append('category_id', this.categoryId());
    for (const tagId of this.selectedTagIds()) {
      formData.append('tags', String(tagId));
    }

    const file = this.selectedFile()!;
    formData.append('file', file, file.name);

    this.creating.set(true);
    this.createError.set(null);
    this.createSuccess.set(null);

    this.http.post<ProductFull>('/api/product/', formData).subscribe({
      next: () => {
        this.creating.set(false);
        this.showCreateForm.set(false);
        this.createSuccess.set('Продукт создан и отправлен на модерацию.');
        this.resetCreateForm();
        this.loadMyProducts();
      },
      error: (err) => {
        this.creating.set(false);
        this.createError.set(this.extractError(err, 'Не удалось создать продукт'));
      },
    });
  }

  private resetCreateForm(): void {
    this.title.set('');
    this.description.set('');
    this.price.set('');
    this.categoryId.set('');
    this.selectedTagIds.set([]);
    this.selectedFile.set(null);
  }

  private loadProfile(): void {
    this.auth.me().subscribe({
      next: (user) => {
        this.userUsername.set(user.username);
        this.userEmail.set(user.email);
        this.loadingProfile.set(false);
      },
      error: (err) => {
        this.profileError.set(this.extractError(err, 'Не удалось загрузить профиль'));
        this.loadingProfile.set(false);
      },
    });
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

  private loadMyProducts(append = false): void {
    const requestId = ++this.productsRequestId;

    let params = new HttpParams()
      .set('limit', String(this.PAGE_SIZE))
      .set('offset', String(append ? this.products().length : 0));

    if (this.statusFilter()) {
      params = params.set('moderation_status', this.statusFilter());
    }

    if (append) {
      this.productsLoadingMore.set(true);
    } else {
      this.productsLoading.set(true);
    }
    this.productsError.set(null);

    this.http.get<Paginated<ProductFull>>('/api/product/my/', { params }).subscribe({
      next: ({ items, pagination }) => {
        if (requestId !== this.productsRequestId) return;

        this.products.update((current) => (append ? [...current, ...items] : items));
        this.totalItems.set(pagination.total_items);
        this.productsLoading.set(false);
        this.productsLoadingMore.set(false);
      },
      error: (err) => {
        if (requestId !== this.productsRequestId) return;

        this.productsError.set(this.extractError(err, 'Не удалось загрузить ваши продукты'));
        this.productsLoading.set(false);
        this.productsLoadingMore.set(false);
      },
    });
  }

  private extractError(err: any, fallback: string): string {
    const detail = err?.error?.detail;
    if (typeof detail === 'string') {
      return detail;
    }
    if (Array.isArray(detail)) {
      const messages = detail
        .map((item: { msg?: string }) => item?.msg)
        .filter((msg): msg is string => Boolean(msg));
      if (messages.length) {
        return messages.join('; ');
      }
    }
    if (err?.status === 401) {
      return 'Требуется авторизация';
    }
    return err?.status ? `${fallback} (код ${err.status})` : fallback;
  }
}
