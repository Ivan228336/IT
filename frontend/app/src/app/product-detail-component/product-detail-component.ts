import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { DatePipe, DecimalPipe } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { Observable, of, switchMap } from 'rxjs';

import { AuthService } from '../shared/services/auth-service';
import {
  ProductCategory,
  ProductFull,
  ProductTag,
} from '../shared/models/product.types';

@Component({
  selector: 'app-product-detail-component',
  imports: [DatePipe, DecimalPipe, RouterLink],
  templateUrl: './product-detail-component.html',
  styleUrl: './product-detail-component.scss',
})
export class ProductDetailComponent implements OnInit {
  private http = inject(HttpClient);
  private route = inject(ActivatedRoute);
  private auth = inject(AuthService);

  public product = signal<ProductFull | null>(null);
  public loading = signal(true);
  public error = signal<string | null>(null);
  public purchaseMessage = signal<string | null>(null);
  public imageFailed = signal(false);

  public currentUserId = signal<number | null>(null);
  public statusLabels: Record<string, string> = {
    PENDING: 'На модерации',
    APPROVED: 'Одобрено',
    REJECTED: 'Отклонено',
    DRAFT: 'Черновик',
  };

  public downloading = signal(false);
  public actionError = signal<string | null>(null);
  public actionSuccess = signal<string | null>(null);

  public editing = signal(false);
  public saving = signal(false);
  public editError = signal<string | null>(null);
  public categories = signal<ProductCategory[]>([]);
  public tags = signal<ProductTag[]>([]);

  public editTitle = signal('');
  public editDescription = signal('');
  public editPrice = signal('');
  public editCategoryId = signal('');
  public editTagIds = signal<number[]>([]);
  public editFile = signal<File | null>(null);

  public isAuthor = computed(() => {
    const item = this.product();
    const userId = this.currentUserId();
    return !!item && userId !== null && item.author.id === userId;
  });

  public canSaveEdit = computed(
    () =>
      Boolean(this.editTitle().trim()) &&
      Boolean(this.editDescription().trim()) &&
      Number(this.editPrice()) > 0 &&
      Boolean(this.editCategoryId()),
  );

  ngOnInit(): void {
    const id = this.route.snapshot.paramMap.get('id');
    if (!id) {
      this.error.set('Товар не найден');
      this.loading.set(false);
      return;
    }

    if (this.auth.token) {
      this.auth.me().subscribe({
        next: (user) => this.currentUserId.set(user.id),
        error: () => this.currentUserId.set(null),
      });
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

  public downloadFile(item: ProductFull): void {
    if (this.downloading()) {
      return;
    }
    this.actionError.set(null);
    this.actionSuccess.set(null);
    this.downloading.set(true);

    this.http
      .get(`/api/product/id/${item.id}/download/`, {
        observe: 'response',
        responseType: 'blob',
      })
      .subscribe({
        next: (response) => {
          if (!response.body) {
            this.downloading.set(false);
            this.actionError.set('Не удалось скачать файл');
            return;
          }

          const filename = this.resolveFilename(
            response.headers.get('Content-Disposition'),
            item,
          );
          const url = URL.createObjectURL(response.body);
          const link = document.createElement('a');
          link.href = url;
          link.download = filename;
          document.body.appendChild(link);
          link.click();
          link.remove();
          window.setTimeout(() => URL.revokeObjectURL(url), 1000);
          this.downloading.set(false);
        },
        error: (err) => {
          void this.extractBlobError(err, 'Не удалось скачать файл').then((message) => {
            this.actionError.set(message);
            this.downloading.set(false);
          });
        },
      });
  }

  public startEdit(item: ProductFull): void {
    this.editTitle.set(item.title);
    this.editDescription.set(item.description);
    this.editPrice.set(String(item.price));
    this.editCategoryId.set(String(item.category.id));
    this.editTagIds.set(item.tags.map((tag) => tag.id));
    this.editFile.set(null);
    this.editError.set(null);
    this.actionError.set(null);
    this.actionSuccess.set(null);
    this.editing.set(true);
    this.loadCatalogs();
  }

  public cancelEdit(): void {
    this.editing.set(false);
    this.editError.set(null);
    this.editFile.set(null);
  }

  public onEditTitleInput(event: Event): void {
    this.editTitle.set((event.target as HTMLInputElement).value);
  }

  public onEditPriceInput(event: Event): void {
    this.editPrice.set((event.target as HTMLInputElement).value);
  }

  public onEditCategoryChange(event: Event): void {
    this.editCategoryId.set((event.target as HTMLSelectElement).value);
  }

  public onEditDescriptionInput(event: Event): void {
    this.editDescription.set((event.target as HTMLTextAreaElement).value);
  }

  public onEditTagToggle(tagId: number, event: Event): void {
    const checked = (event.target as HTMLInputElement).checked;
    this.editTagIds.update((ids) =>
      checked ? [...ids, tagId] : ids.filter((id) => id !== tagId),
    );
  }

  public onEditFileChange(event: Event): void {
    const input = event.target as HTMLInputElement;
    this.editFile.set(input.files?.[0] ?? null);
  }

  public saveEdit(event: Event): void {
    event.preventDefault();
    const current = this.product();
    if (!current || !this.canSaveEdit() || this.saving()) {
      return;
    }

    const payload: Record<string, unknown> = {};
    const title = this.editTitle().trim();
    const description = this.editDescription().trim();
    const price = this.editPrice().trim();
    const categoryId = Number(this.editCategoryId());
    const tagIds = [...this.editTagIds()].sort((a, b) => a - b);
    const currentTagIds = current.tags.map((tag) => tag.id).sort((a, b) => a - b);

    if (title !== current.title) payload['title'] = title;
    if (description !== current.description) payload['description'] = description;
    if (Number(price) !== Number(current.price)) payload['price'] = price;
    if (categoryId !== current.category.id) payload['category_id'] = categoryId;
    if (tagIds.join(',') !== currentTagIds.join(',')) payload['tags'] = tagIds;

    const file = this.editFile();
    if (!Object.keys(payload).length && !file) {
      this.editing.set(false);
      this.actionSuccess.set('Изменений нет');
      return;
    }

    this.saving.set(true);
    this.editError.set(null);
    this.actionError.set(null);
    this.actionSuccess.set(null);

    const baseUrl = `/api/product/${current.id}/`;
    let request$: Observable<ProductFull> = Object.keys(payload).length
      ? this.http.patch<ProductFull>(baseUrl, payload)
      : of(current);

    if (file) {
      request$ = request$.pipe(
        switchMap(() => {
          const formData = new FormData();
          formData.append('file', file, file.name);
          return this.http.patch<ProductFull>(`${baseUrl}file/`, formData);
        }),
      );
    }

    request$.subscribe({
      next: (updated) => {
        this.saving.set(false);
        this.product.set(updated);
        this.editing.set(false);
        this.editFile.set(null);
        this.imageFailed.set(false);
        this.actionSuccess.set(
          updated.moderation_status === 'PENDING'
            ? 'Карточка обновлена и отправлена на модерацию.'
            : 'Карточка обновлена.',
        );
      },
      error: (err) => {
        this.saving.set(false);
        this.editError.set(this.extractError(err, 'Не удалось сохранить изменения'));
      },
    });
  }

  private loadCatalogs(): void {
    const current = this.product();

    this.http.get<ProductCategory[]>('/api/product/categories/').subscribe({
      next: (categories) => {
        const list = [...categories];
        if (current && !list.some((category) => category.id === current.category.id)) {
          list.push(current.category);
        }
        this.categories.set(list);
      },
      error: () => {
        this.categories.set(current ? [current.category] : []);
      },
    });

    this.http.get<ProductTag[]>('/api/product/tags/').subscribe({
      next: (tags) => {
        const list = [...tags];
        for (const tag of current?.tags ?? []) {
          if (!list.some((item) => item.id === tag.id)) {
            list.push(tag);
          }
        }
        this.tags.set(list);
      },
      error: () => {
        this.tags.set(current?.tags ?? []);
      },
    });
  }

  private resolveFilename(disposition: string | null, item: ProductFull): string {
    const match = disposition
      ? /filename\*?=(?:UTF-8'')?["']?([^"';]+)/i.exec(disposition)
      : null;
    if (match?.[1]) {
      const raw = match[1].trim();
      try {
        return decodeURIComponent(raw);
      } catch {
        return raw;
      }
    }
    const fromUrl = item.file?.split('/').pop();
    return fromUrl || `product-${item.id}`;
  }

  private async extractBlobError(err: any, fallback: string): Promise<string> {
    const error = err?.error;
    if (error instanceof Blob) {
      try {
        const text = await error.text();
        const parsed = JSON.parse(text);
        if (typeof parsed?.detail === 'string') {
          return parsed.detail;
        }
      } catch {
        // Тело ошибки не JSON — используем статус ниже.
      }
    } else if (typeof error?.detail === 'string') {
      return error.detail;
    }

    if (err?.status === 403) {
      return 'Нет доступа к файлу';
    }
    if (err?.status === 404) {
      return 'Файл не найден';
    }
    return err?.status ? `${fallback} (код ${err.status})` : fallback;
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
    if (err?.status === 403) {
      return 'Нет прав на редактирование этого продукта';
    }
    if (err?.status === 401) {
      return 'Требуется авторизация';
    }
    return err?.status ? `${fallback} (код ${err.status})` : fallback;
  }
}
