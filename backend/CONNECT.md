# CONNECT — руководство для фронтенда

Всё, что нужно, чтобы подключиться к бэкенду IP Marketplace без ошибок: базовый URL, CORS, авторизация, форматы запросов/ответов, полный список ручек и сценарии работы.

## 1. База и окружение

- Backend локально: `http://localhost:8000`
- Базовый префикс API: `http://localhost:8000/api`
- Swagger UI: `http://localhost:8000/api/docs`
- OpenAPI JSON: `http://localhost:8000/api/openapi.json`
- Django Admin (для модератора/арбитра): `http://localhost:8000/admin/`

В Angular окружении задайте базовый URL, например:

```ts
// environment.ts
export const environment = {
  apiUrl: 'http://localhost:8000/api',
  mediaUrl: 'http://localhost:8000', // для относительных ссылок /media/...
};
```

### CORS

Бэкенд отдаёт CORS-заголовки для Origin из списка `CORS_ALLOWED_ORIGINS` (переменная `.env` бэкенда, через запятую). По умолчанию разрешены:

- `http://localhost:4200`
- `http://127.0.0.1:4200`

Если фронт запущен на другом порту/домене, добавьте его Origin в `CORS_ALLOWED_ORIGINS` в `.env` и перезапустите `backend`. Поддерживаются preflight-запросы `OPTIONS`, заголовки `Authorization`, `Content-Type`, `Accept`, `X-Requested-With`. Cookies не используются — авторизация только через `Authorization: Bearer <access>`.

## 2. Авторизация и токены

1. Пользователь регистрируется: `POST /api/auth/register/` (JSON).
2. На email приходит ссылка `${FRONTEND_URL}/verify?token=<jwt>`. Фронт на маршруте `/verify` берёт `token` из query и вызывает `POST /api/auth/verify` с `{"token": "..."}`.
3. В ответ `verify` и `authorization` возвращаются `access`, `refresh`, `access_exp`, `refresh_exp`. Сохраните их (localStorage/sessionStorage или memory + refresh в localStorage).
4. Все защищённые запросы: заголовок `Authorization: Bearer ${access}`.
5. Access живёт 15 минут, refresh — 1 день. При `401` на защищённой ручке вызовите `POST /api/auth/update_tokens` с `{"refresh": "..."}` и повторите исходный запрос с новым `access`. Если refresh тоже невалиден (`401`) — очистите токены и отправьте на логин.
6. Если до истечения refresh осталось ≤ 12 часов, `update_tokens` вернёт **новый** refresh — обязательно замените сохранённый старый на новый.
7. Логаут: `POST /api/auth/logout` с `Authorization: Bearer <access>` и телом `{"refresh": "..."}`; после него очистите токены. Старые токены попадают в blacklist.

Даты `access_exp`/`refresh_exp`:

- в `authorization` и `update_tokens` — ISO-строки (`"2026-01-01T12:15:00+07:00"`);
- в `verify` — Unix-таймстампы в секундах (числа). Учитывайте это при парсинге.

### Пример HTTP-обёртки (fetch)

```ts
const API = environment.apiUrl;

async function request(path: string, options: RequestInit = {}, retry = true) {
  const access = localStorage.getItem('access');
  const headers = new Headers(options.headers || {});
  if (access) headers.set('Authorization', `Bearer ${access}`);
  if (options.body && !(options.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  const res = await fetch(`${API}${path}`, { ...options, headers });

  if (res.status === 401 && retry && localStorage.getItem('refresh') && !path.startsWith('/auth/')) {
    const ok = await refreshTokens();
    if (ok) return request(path, options, false);
    localStorage.removeItem('access');
    localStorage.removeItem('refresh');
  }
  return res;
}

async function refreshTokens(): Promise<boolean> {
  const refresh = localStorage.getItem('refresh');
  if (!refresh) return false;
  const res = await fetch(`${API}/auth/update_tokens`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ refresh }),
  });
  if (!res.ok) return false;
  const data = await res.json();
  localStorage.setItem('access', data.access);
  localStorage.setItem('refresh', data.refresh);
  return true;
}
```

### Разбор ошибок

Форматы ответов с ошибкой различаются:

| Код | Где | Формат |
|---|---|---|
| `400`, `403`, `404`, `409` (ручки product/wallet/deals) | `HttpError` | `{"detail": "Текст"}` |
| `401` (защищённые ручки) | Ninja auth | `{"detail": "Unauthorized"}` |
| `401`, `400`, `409` (`/api/auth/...`) | auth-модуль | `{"error": "...", "detail": "..."}` или `{"error": "..."}` |
| `422` | валидация pydantic | `{"detail": [{"type": "...", "loc": ["body", "payload", "field"], "msg": "..."}]}` |

Универсальный хелпер:

```ts
function extractError(body: any): string {
  if (!body) return 'Ошибка запроса';
  if (typeof body.detail === 'string') return body.detail;
  if (typeof body.error === 'string') return body.detail ? `${body.error}: ${body.detail}` : body.error;
  if (Array.isArray(body.detail)) {
    return body.detail.map((e: any) => `${(e.loc || []).slice(-1)[0]}: ${e.msg}`).join('; ');
  }
  return 'Ошибка запроса';
}
```

Для `422` поля `loc` выглядят как `["body", "payload", "email"]` (JSON) или `["body", "payload", "price"]` (Form). Берите последний элемент `loc` — это имя поля.

## 3. Сводная таблица ручек

Пути указаны **точно**, слеш в конце важен. `auth` — нужен `Authorization: Bearer <access>`.

### Авторизация и пользователи

| Метод | Путь | Auth | Назначение |
|---|---|---|---|
| POST | `/api/auth/register/` | нет | Регистрация (JSON) |
| GET | `/api/auth/register/check-email?email=...` | нет | Проверка занятости email |
| POST | `/api/auth/verify` | нет | Подтверждение email по токену, выдача токенов |
| POST | `/api/auth/authorization` | нет | Вход по email/паролю |
| POST | `/api/auth/update_tokens` | нет | Обновление пары токенов по refresh |
| POST | `/api/auth/logout` | да | Выход (blacklist токенов) |
| POST | `/api/auth/recovery_pass` | нет | Восстановление пароля (новый пароль на email) |
| GET | `/api/auth/me/` | да | Текущий пользователь, роли и флаги прав |

### Объекты ИС

| Метод | Путь | Auth | Назначение |
|---|---|---|---|
| GET | `/api/product/all/` | нет | Каталог одобренных продуктов (фильтры, пагинация) |
| GET | `/api/product/id/{id}/` | опционально | Полная карточка продукта |
| GET | `/api/product/categories/` | нет | Справочник категорий |
| GET | `/api/product/tags/` | нет | Справочник тегов |
| POST | `/api/product/` | да | Создать продукт (multipart) → на модерацию |
| PATCH | `/api/product/{id}/` | да (автор) | Редактировать продукт (JSON) |
| PATCH | `/api/product/{id}/file/` | да (автор) | Заменить файл (multipart) |
| PATCH | `/api/product/{id}/image/` | да (автор) | Заменить изображение-обложку (multipart) |
| DELETE | `/api/product/{id}/` | да (автор) | Удалить продукт |
| GET | `/api/product/my/` | да | Мои продукты (все статусы) |
| GET | `/api/product/moderation/` | да (модератор) | Очередь модерации |
| POST | `/api/product/id/{id}/moderate/` | да (модератор) | Одобрить/отклонить продукт |
| GET | `/api/product/id/{id}/download/` | да | Скачать файл продукта |

### Счёт

| Метод | Путь | Auth | Назначение |
|---|---|---|---|
| GET | `/api/wallet/` | да | Баланс и замороженные средства |
| POST | `/api/wallet/deposit/` | да | Пополнить счёт (учебное) |
| GET | `/api/wallet/transactions/` | да | История операций (пагинация) |

### Сделки и арбитраж

| Метод | Путь | Auth | Назначение |
|---|---|---|---|
| POST | `/api/deals/` | да | Купить продукт (создать сделку) |
| GET | `/api/deals/` | да | Мои сделки (фильтры `role`, `status`) |
| GET | `/api/deals/disputes/` | да (арбитр) | Очередь споров |
| GET | `/api/deals/{id}/` | да | Карточка сделки |
| POST | `/api/deals/{id}/confirm/` | да (покупатель) | Подтвердить получение |
| POST | `/api/deals/{id}/dispute/` | да (покупатель) | Открыть спор |
| POST | `/api/deals/{id}/resolve/` | да (арбитр) | Решение по спору |

### Служебная

| Метод | Путь | Auth | Назначение |
|---|---|---|---|
| GET | `/api/health/` | нет | Проверка доступности (`OK`, text/plain) |

## 4. Форматы данных

### Пагинация

Все списки (`all/`, `my/`, `moderation/`, `transactions/`, `deals/`, `disputes/`) принимают query `limit` (по умолчанию `100`, ≥ 1) и `offset` (по умолчанию `0`, ≥ 0) и отвечают:

```json
{
  "items": [],
  "pagination": {"total_items": 25, "offset": 0, "limit": 100}
}
```

`limit < 1` или `offset < 0` → `422`.

### Суммы и даты

- Деньги — строки с точкой: `"100.00"`.
- Даты — ISO 8601 с часовым поясом: `"2026-01-01T12:00:00+07:00"`.
- Ссылка на файл/фото (`file`, `photo`) — относительный путь `/media/...` или `null`. Для отображения подставляйте `environment.mediaUrl + url`.

### Объекты

**Краткая карточка продукта** (`items` в `/api/product/all/`):

```json
{
  "id": 1,
  "title": "Курс Python",
  "price": "250.50",
  "image": "/media/products/images/2026/01/01/cover.png",
  "category": {"id": 2, "name": "Курсы", "slug": "kursy", "parent_id": null},
  "author": {"id": 3, "username": "author", "average_rating": 0.0, "photo": null}
}
```

**Полная карточка продукта** (`/api/product/id/{id}/`, `my/`, `moderation/`, create/patch):

```json
{
  "id": 1,
  "title": "Курс Python",
  "description": "Подробное описание",
  "price": "250.50",
  "file": "/media/products/files/2026/01/01/guide.pdf",
  "image": "/media/products/images/2026/01/01/cover.png",
  "moderation_status": "APPROVED",
  "moderation_comment": "",
  "moderated_at": "2026-01-01T10:00:00+07:00",
  "created_at": "2026-01-01T09:00:00+07:00",
  "updated_at": "2026-01-01T10:00:00+07:00",
  "category": {"id": 2, "name": "Курсы", "slug": "kursy", "parent_id": null},
  "tags": [{"id": 1, "name": "python"}],
  "author": {"id": 3, "username": "author", "average_rating": 0.0, "photo": null}
}
```

`file` равен `null`, если файла нет или у текущего пользователя нет прав на файл (аноним, не покупавший пользователь, покупатель с активной/возвращённой сделкой). `image` — URL обложки или `null`, если она не загружена; обложка публична для всех, кто видит карточку (включая каталог `all/`), и не требует авторизации при загрузке по URL. В `all/` полей модерации и `file` нет, но `image` есть.

**Статусы продукта**: `DRAFT` (Черновик), `PENDING` (На модерации), `APPROVED` (Одобрено), `REJECTED` (Отклонено).

**Сделка** (`DealSchema`):

```json
{
  "id": 5,
  "product": {
    "id": 1,
    "title": "Курс Python",
    "price": "100.00",
    "category": {"id": 2, "name": "Курсы", "slug": "kursy", "parent_id": null}
  },
  "buyer": {"id": 7, "username": "buyer", "email": "buyer@example.com"},
  "seller": {"id": 3, "username": "author", "email": "author@example.com"},
  "amount": "100.00",
  "status": "AWAITING_CONFIRMATION",
  "status_display": "Ожидает подтверждения покупателем",
  "buyer_comment": "",
  "arbitrator_decision": "",
  "arbitrator_comment": "",
  "resolved_at": null,
  "created_at": "2026-01-01T12:00:00+07:00",
  "updated_at": "2026-01-01T12:00:00+07:00"
}
```

**Статусы сделки**:

| Код | Подпись | Что показывать |
|---|---|---|
| `AWAITING_CONFIRMATION` | Ожидает подтверждения покупателем | Покупателю — кнопки «Подтвердить» и «Открыть спор»; продавцу — «Ожидает подтверждения» |
| `DISPUTED` | Спор (в арбитраже) | Обеим сторонам — статус спора и комментарий покупателя; арбитру — форма решения |
| `COMPLETED` | Завершена | Всё хорошо, покупателю доступен файл |
| `REFUNDED` | Возврат средств покупателю | Спор решён в пользу покупателя, доступ к файлу не выдан |
| `RESOLVED_SELLER` | Спор решён в пользу автора | Деньги у автора, покупателю доступен файл |

**Транзакция** (`items` в `/api/wallet/transactions/`):

```json
{
  "id": 10,
  "type": "ESCROW_HOLD",
  "type_display": "Заморозка средств по сделке",
  "amount": "-100.00",
  "comment": "Покупка «Курс Python»",
  "deal_id": 5,
  "created_at": "2026-01-01T12:00:00+07:00"
}
```

Типы: `DEPOSIT` (Пополнение счёта), `ESCROW_HOLD` (Заморозка средств по сделке), `ESCROW_REFUND` (Возврат средств по сделке), `PAYOUT` (Выплата по сделке). `amount` со знаком: «+» — поступление, «−» — списание.

**Пользователь** (`GET /api/auth/me/`):

```json
{
  "id": 7,
  "username": "buyer",
  "email": "buyer@example.com",
  "photo": null,
  "average_rating": 0.0,
  "roles": ["Buyer"],
  "is_moderator": false,
  "is_arbitrator": false
}
```

`is_moderator` — показывать пункт меню «Модерация», `is_arbitrator` — «Арбитраж». Суперпользователь имеет оба флага `true`.

## 5. Подробные примеры по ручкам

### Регистрация и вход

```ts
// Регистрация
await fetch(`${API}/auth/register/`, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    username: 'author',
    email: 'author@example.com',       // trim перед отправкой, паттерн валидируется до нормализации
    password: 'Str0ng!Pass1',
    confirm_password: 'Str0ng!Pass1',
  }),
});
// 201 {"success": true, "message": "User successfully created"}
// 409 {"error": "Email is busy", "detail": "This email already used"}
// 409 {"error": "Username is busy", "detail": "This username already used"}
// 422 ...
```

Требования к паролю: 8–128 символов, заглавная и строчная латинские буквы, цифра, спецсимвол (`~!@#%^&*_-+=`|\\(){}[]:;"'<>,.?/$`), без символов валют. Username: до 30 символов, без пробелов, латиница/цифры/спецсимволы, не начинается и не заканчивается спецсимволом.

```ts
// Проверка email (до отправки формы, debounce)
const res = await fetch(`${API}/auth/register/check-email?email=${encodeURIComponent(email)}`);
// 200 {"message": "Email is available", "error": null, "available": true}
// 409 {"message": null, "error": "Email is not available", "available": false}

// Подтверждение email (страница /verify?token=...)
const res = await fetch(`${API}/auth/verify`, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ token }),
});
// 200 {"success": true, "message": "Email confirmed", "access": "...", "refresh": "...",
//      "access_exp": 1767240000, "refresh_exp": 1767326400}
// 400 {"error": "Ссылка устарела"} | {"error": "Недействительная ссылка"}
// 404 {"error": "Пользователь не найден"}

// Вход
const res = await fetch(`${API}/auth/authorization`, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ email: email.trim(), password }),
});
// 200 {"success": true, "access": "...", "refresh": "...",
//      "access_exp": "2026-01-01T12:15:00+07:00", "refresh_exp": "2026-01-02T12:00:00+07:00"}
// 401 {"error": "user authorization failed", "detail": "User not exists/can`t authorization"}
```

Неподтверждённый email при входе тоже даёт `401` — показывайте пользователю подсказку проверить почту.

```ts
// Обновление токенов
await fetch(`${API}/auth/update_tokens`, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ refresh }),
});
// 200 {"success": true, "access": "...", "refresh": "...", "access_exp": "...", "refresh_exp": "..."}
// 400 {"error": "token is empty", "detail": "Refresh token is required"}
// 401 {"error": "...", "detail": "..."}

// Логаут
await fetch(`${API}/auth/logout`, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${access}` },
  body: JSON.stringify({ refresh }),
});
// 200 {"success": true, "message": "Logout was successfully"}
// 400 {"error": "invalid tokens"}
// 401 {"detail": "Unauthorized"}

// Восстановление пароля
await fetch(`${API}/auth/recovery_pass`, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ email: email.trim() }),
});
// 200 {"success": true, "message": "Password sent"}
// 400 {"error": "User with email user@example.com does not exist"}
```

### Каталог и карточка продукта

```ts
// Каталог: фильтры опциональны
const params = new URLSearchParams({
  search: 'python',
  category_id: '2',
  price_min: '100',
  price_max: '500',
  tag_id: '1',
  limit: '20',
  offset: '0',
});
const res = await fetch(`${API}/product/all/?${params}`);
// 200 { items: ShortProductCard[], pagination: {total_items, offset, limit} }

// Полная карточка. Если пользователь залогинен, передайте Authorization —
// тогда автор/модератор/арбитр/покупатель увидят file и скрытые статусы.
const detail = await fetch(`${API}/product/id/${id}/`, {
  headers: access ? { Authorization: `Bearer ${access}` } : {},
});
// 200 FullProductCard; 404 {"detail": "Продукт не найден"} (не одобрен или не существует)

// Справочники
const categories = await (await fetch(`${API}/product/categories/`)).json(); // [{id, name, slug, parent_id}]
const tags = await (await fetch(`${API}/product/tags/`)).json();             // [{id, name}]
```

### Создание и редактирование продукта

Создание и замена файла — строго `multipart/form-data`; **не** выставляйте `Content-Type` вручную (браузер сам добавит boundary). `tags` передаётся как повторяющееся поле формы.

```ts
const form = new FormData();
form.append('title', 'Курс Python');
form.append('description', 'Подробное описание');
form.append('price', '250.50');
form.append('category_id', String(categoryId));
selectedTagIds.forEach((id) => form.append('tags', String(id))); // несколько раз!
if (file) form.append('file', file, file.name);
if (image) form.append('image', image, image.name); // опционально: обложка (валидное изображение)

const res = await fetch(`${API}/product/`, {
  method: 'POST',
  headers: { Authorization: `Bearer ${access}` }, // Content-Type НЕ указывать
  body: form,
});
// 200 FullProductCard (moderation_status: "PENDING", image — URL обложки или null)
// 400 {"detail": "Категория не найдена"} | {"detail": "Некоторые теги не найдены"} |
//     {"detail": "Файл не является изображением"}
// 401 {"detail": "Unauthorized"}
// 422 {"detail": [{"loc": ["body", "payload", "price"], "msg": "..."}]}
```

Редактирование — JSON, все поля опциональны; `tags` — полный массив ID (замена списка):

```ts
const res = await fetch(`${API}/product/${id}/`, {
  method: 'PATCH',
  headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${access}` },
  body: JSON.stringify({
    title: 'Новое название',
    description: 'Новое описание',
    price: '199.00',
    category_id: 2,
    tags: [1, 2],
  }),
});
// 200 FullProductCard; 400/403/404/422
// Если продукт был APPROVED или REJECTED — после изменений снова PENDING.
```

Замена файла:

```ts
const form = new FormData();
form.append('file', file, file.name);
const res = await fetch(`${API}/product/${id}/file/`, {
  method: 'PATCH',
  headers: { Authorization: `Bearer ${access}` }, // Content-Type НЕ указывать
  body: form,
});
// 200 FullProductCard; 422 если файл не передан; 403/404
```

Замена изображения-обложки:

```ts
const form = new FormData();
form.append('image', image, image.name);
const res = await fetch(`${API}/product/${id}/image/`, {
  method: 'PATCH',
  headers: { Authorization: `Bearer ${access}` }, // Content-Type НЕ указывать
  body: form,
});
// 200 FullProductCard (новый image; если продукт был APPROVED/REJECTED — снова PENDING)
// 400 {"detail": "Файл не является изображением"}
// 422 если изображение не передано; 403/404
```

Показ обложки на фронте: `<img [src]="environment.mediaUrl + product.image">`, если `product.image` не `null`. В каталоге `GET /api/product/all/` поле `image` уже присутствует в каждой краткой карточке.

Удаление:

```ts
const res = await fetch(`${API}/product/${id}/`, {
  method: 'DELETE',
  headers: { Authorization: `Bearer ${access}` },
});
// 200 {"success": true, "message": "Продукт успешно удален"}
// 400 {"detail": "Нельзя удалить продукт, по которому уже есть сделки"}
```

Мои продукты и модерация:

```ts
// Мои продукты (в том числе PENDING/REJECTED с комментарием модератора)
const res = await fetch(`${API}/product/my/?limit=20&offset=0`, {
  headers: { Authorization: `Bearer ${access}` },
});
// Опциональный фильтр: &moderation_status=PENDING

// Очередь модерации (только для роли Moderator/Admin)
const queue = await fetch(`${API}/product/moderation/?limit=20&offset=0`, {
  headers: { Authorization: `Bearer ${access}` },
});
// По умолчанию moderation_status=PENDING; чтобы получить все — moderation_status=

// Решение модератора
await fetch(`${API}/product/id/${id}/moderate/`, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${access}` },
  body: JSON.stringify({ moderation_status: 'REJECTED', comment: 'Нарушены авторские права' }),
});
// 200 FullProductCard
// 400 {"detail": "При отклонении нужно указать причину"}
// 403 {"detail": "Недостаточно прав: требуется роль модератора"}
```

### Скачивание файла

Ссылку `file` из карточки нельзя просто вставить в `<a href>` — бэкенд требует `Authorization`. Скачивайте через `fetch` с токеном и отдавайте blob:

```ts
const res = await fetch(`${API}/product/id/${id}/download/`, {
  headers: { Authorization: `Bearer ${access}` },
});
if (!res.ok) {
  const err = await res.json(); // {"detail": "Нет доступа к файлу продукта"}
  throw new Error(err.detail);
}
const blob = await res.blob();
const url = URL.createObjectURL(blob);
const a = document.createElement('a');
a.href = url;
a.download = 'product-file'; // имя можно взять из Content-Disposition
a.click();
URL.revokeObjectURL(url);
```

Кто имеет доступ к файлу: автор, модератор, арбитр, staff и покупатель, у которого сделка по этому продукту в статусе `COMPLETED` или `RESOLVED_SELLER`. Пока сделка `AWAITING_CONFIRMATION` или `DISPUTED` — `403`.

### Счёт

```ts
// Баланс и замороженные средства
const wallet = await (await fetch(`${API}/wallet/`, {
  headers: { Authorization: `Bearer ${access}` },
})).json();
// {"balance": "900.00", "frozen": "100.00"}
// frozen — сумма активных сделок покупателя (ожидают подтверждения или в споре)

// Пополнение (учебное)
const res = await fetch(`${API}/wallet/deposit/`, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${access}` },
  body: JSON.stringify({ amount: '500.00' }),
});
// 200 {"balance": "1400.00", "frozen": "100.00"}
// 422 если amount <= 0 или неверный формат (максимум 12 цифр до точки, 2 после)

// История операций
const history = await (await fetch(`${API}/wallet/transactions/?limit=20&offset=0`, {
  headers: { Authorization: `Bearer ${access}` },
})).json();
```

### Сделки

```ts
// Покупка
const res = await fetch(`${API}/deals/`, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${access}` },
  body: JSON.stringify({ product_id: productId }),
});
// 201 DealSchema (status: "AWAITING_CONFIRMATION")
// 404 {"detail": "Продукт не найден"}
// 400 {"detail": "Продукт недоступен для покупки" | "Нельзя купить собственный продукт" |
//      "Вы уже купили этот продукт или сделка по нему уже идёт" | "Недостаточно средств на счёте"}

// Список сделок
// role: 'buyer' | 'seller' (не указан — все, где я участник); status — опционально
const deals = await (await fetch(`${API}/deals/?role=buyer&limit=20&offset=0`, {
  headers: { Authorization: `Bearer ${access}` },
})).json();

// Карточка сделки
const deal = await (await fetch(`${API}/deals/${dealId}/`, {
  headers: { Authorization: `Bearer ${access}` },
})).json();
// 403 {"detail": "Нет доступа к сделке"}; 404 {"detail": "Сделка не найдена"}

// Подтверждение (только покупатель)
await fetch(`${API}/deals/${dealId}/confirm/`, {
  method: 'POST',
  headers: { Authorization: `Bearer ${access}` },
});
// 200 DealSchema (status: "COMPLETED")
// 403 {"detail": "Подтвердить сделку может только покупатель"}
// 400 {"detail": "Подтвердить можно только сделку, ожидающую подтверждения"}

// Спор (только покупатель)
await fetch(`${API}/deals/${dealId}/dispute/`, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${access}` },
  body: JSON.stringify({ comment: 'Файл не открывается' }),
});
// 200 DealSchema (status: "DISPUTED")
// 400 {"detail": "Нужно указать причину спора"}
// 403 {"detail": "Открыть спор может только покупатель"}

// Очередь арбитра (только is_arbitrator)
const disputes = await (await fetch(`${API}/deals/disputes/?limit=20&offset=0`, {
  headers: { Authorization: `Bearer ${access}` },
})).json();

// Решение арбитра
await fetch(`${API}/deals/${dealId}/resolve/`, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${access}` },
  body: JSON.stringify({ decision: 'REFUND', comment: 'Средства возвращены покупателю' }),
});
// decision: "REFUND" — вернуть покупателю (статус REFUNDED)
//           "SELLER" — выплатить автору (статус RESOLVED_SELLER)
// 200 DealSchema
// 400 {"detail": "Нужно указать комментарий для покупателя" | "Решение можно вынести только по спору"}
// 403 {"detail": "Недостаточно прав: требуется роль арбитра"}
```

## 6. Сценарии для UI

### Покупка (покупатель)

1. `GET /api/wallet/` — проверьте, что `balance` ≥ цены продукта; иначе предложите пополнить (`POST /api/wallet/deposit/`).
2. `POST /api/deals/` с `product_id`.
3. Сделка в статусе `AWAITING_CONFIRMATION`: покажите карточку сделки (`GET /api/deals/{id}/`), кнопки «Подтвердить получение» и «Открыть спор».
4. «Подтвердить» → `POST .../confirm/` → статус `COMPLETED`, после этого `GET /api/product/id/{id}/` вернёт `file` и доступно скачивание.
5. «Открыть спор» → запросите комментарий → `POST .../dispute/` → статус `DISPUTED`. После решения арбитра в сделке появятся `status` (`REFUNDED`/`RESOLVED_SELLER`), `arbitrator_decision`, `arbitrator_comment`, `resolved_at` — обязательно покажите покупателю комментарий арбитра.

### Продажа (автор)

1. Создайте продукт (`POST /api/product/`), дождитесь модерации. Отслеживайте статус в `/api/product/my/`; при `REJECTED` показывайте `moderation_comment`.
2. Входящие сделки — `GET /api/deals/?role=seller`. Пока сделка `AWAITING_CONFIRMATION`, ждите подтверждения покупателя; при `DISPUTED` следите за решением арбитра.
3. После `COMPLETED` или `RESOLVED_SELLER` деньги поступят на баланс (`GET /api/wallet/`, транзакция `PAYOUT`).

### Модератор

1. Меню доступно при `me.is_moderator === true`.
2. `GET /api/product/moderation/` — очередь `PENDING`.
3. `POST /api/product/id/{id}/moderate/` с `APPROVED` или `REJECTED`+комментарий. Альтернатива — Django Admin (`/admin/`), раздел «интеллектуальная собственность».
4. После `APPROVED` продукт появляется в `/api/product/all/`.

### Арбитр

1. Меню доступно при `me.is_arbitrator === true`.
2. `GET /api/deals/disputes/` — споры (сначала старые). В сделке доступны `buyer_comment`, товар, покупатель, продавец, сумма.
3. `POST /api/deals/{id}/resolve/` с решением и обязательным комментарием. Альтернатива — Django Admin (`/admin/`), раздел «сделки».

## 7. Частые проблемы

| Симптом | Причина / решение |
|---|---|
| CORS-ошибка в браузере | Origin фронта не в `CORS_ALLOWED_ORIGINS` на бэкенде. Добавьте его в `.env` и перезапустите `backend`. |
| `401 {"detail": "Unauthorized"}` | Не передан/просрочен/невалиден access. Обновите через `/api/auth/update_tokens` или попросите войти заново. |
| `422` на создании продукта | Неверный `Content-Type` (нужен multipart, не задавайте его вручную), не переданы обязательные поля или `price`/`title` не прошли ограничения. Смотрите `loc` в `detail`. |
| `409` на `check-email` | Email занят — это не ошибка сети, поле `available: false`. |
| `file: null` в карточке продукта | Нет прав на файл (аноним/не покупатель) или у продукта нет файла. Для скачивания нужен авторизованный запрос. |
| `403 "Недостаточно прав..."` | Текущему пользователю не хватает роли (`Moderator`/`Arbitrator`) — проверьте `me.is_moderator`/`me.is_arbitrator` и скрывайте раздел. |
| `404` на продукте, который есть в админке | Продукт не `APPROVED` — публично не виден; автор/модератор/арбитр видят его с токеном. |
| `404` при запросе без слеша | Слеш в конце пути обязателен: `/api/product/all/`, `/api/product/my/`, `/api/wallet/` и т.д. Точные пути — в таблицах выше и в `/api/openapi.json`. |
| `POST /api/product/` → `405`/`404` | Используйте точный путь `/api/product/` (со слешем) и метод `POST`. |
| `access_exp` из `/verify` — число | `verify` возвращает Unix-таймстамп, `authorization`/`update_tokens` — ISO-строку. |
