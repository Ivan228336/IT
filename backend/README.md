# IP Marketplace — Backend

Бэкенд сервиса управления интеллектуальной собственностью: торговая площадка, где авторы публикуют цифровые продукты (книги, курсы, код, чертежи и т.п.), модератор проверяет их перед публикацией, а покупатели оплачивают через защищённую сделку с удержанием средств (эскроу) и арбитражем при спорах.

## Содержание

- [Стек](#стек)
- [Быстрый запуск](#быстрый-запуск)
- [Структура проекта](#структура-проекта)
- [Роли и доступ](#роли-и-доступ)
- [Бизнес-процессы](#бизнес-процессы)
- [Модели и статусы](#модели-и-статусы)
- [API](#api)
  - [Общие правила](#общие-правила)
  - [Авторизация и пользователи](#авторизация-и-пользователи)
  - [Объекты ИС](#объекты-ис)
  - [Счёт и транзакции](#счёт-и-транзакции)
  - [Сделки и арбитраж](#сделки-и-арбитраж)
  - [Служебные](#служебные)
- [Django Admin](#django-admin)
- [Тестирование](#тестирование)
- [Развёртывание и продакшен](#развёртывание-и-продакшен)

## Стек

- Python 3.13, Django 5.2.9
- django-ninja 1.6.2 (API + OpenAPI), pydantic 2
- PostgreSQL (PostGIS 15), Redis (кеш и blacklist токенов)
- Celery (отправка email), SMTP / console backend
- Gunicorn, WhiteNoise, Docker Compose
- JWT (PyJWT), access 15 минут, refresh 1 день

## Быстрый запуск

Требуется Docker и заполненный `.env` в корне `backend/`. В `.env` должны быть как минимум:

| Переменная | Назначение |
|---|---|
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, `POSTGRES_PORT` | Подключение к PostgreSQL |
| `DJANGO_SECRET_KEY` | Секретный ключ Django |
| `DJANGO_DEBUG` | Режим отладки (`True`/`False`) |
| `DJANGO_TIMEZONE`, `DJANGO_ADMIN_TITLE` | Часовой пояс и заголовок админки |
| `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | Брокер Celery |
| `REDIS_LOCATION`, `REDIS_BLACKLIST_LOCATION` | Кеш и blacklist токенов |
| `EMAIL_TEST_MODE`, `EMAIL_DEFAULT_FROM`, `EMAIL_TEST_ADDRESS` | Почта: тестовый режим/адрес по умолчанию |
| `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | SMTP Gmail (нужны при `EMAIL_TEST_MODE=False`) |
| `FRONTEND_URL` | Адрес фронта для ссылки подтверждения email (`${FRONTEND_URL}/verify?token=...`) |
| `CORS_ALLOWED_ORIGINS` | Необязательно. Список Origin фронта через запятую, по умолчанию `http://localhost:4200,http://127.0.0.1:4200` |

Команды (выполнять из каталога `backend/`):

```bash
docker compose up -d --build
docker compose ps
docker compose logs -f backend
```

При старте контейнер `backend` сам создаёт каталоги логов, применяет миграции (`migrate --noinput`), собирает статику (`collectstatic --noinput`) и запускает gunicorn на порту `8000`.

Адреса после запуска:

- API: `http://localhost:8000/api/`
- Swagger UI: `http://localhost:8000/api/docs`
- OpenAPI JSON: `http://localhost:8000/api/openapi.json`
- Django Admin: `http://localhost:8000/admin/`
- Healthcheck: `http://localhost:8000/api/health/`

Тесты:

```bash
docker compose exec -T backend python manage.py test --noinput -v 1
```

> Тестовая БД — `test_db`. Если тесты прервались аварийно и следующий запуск жалуется, что `test_db` уже существует, удалите её:
> `docker compose exec -T db psql -U "$POSTGRES_USER" -d postgres -c "DROP DATABASE IF EXISTS test_db;"` (значения переменных подставит окружение контейнера) или
> `docker compose exec -T backend python -c "import os, psycopg2; c=psycopg2.connect(host=os.environ['POSTGRES_HOST'], dbname='postgres', user=os.environ['POSTGRES_USER'], password=os.environ['POSTGRES_PASSWORD']); c.autocommit=True; c.cursor().execute('DROP DATABASE IF EXISTS test_db')"`.

## Структура проекта

```text
config/                     настройки, urls, wsgi, celery
docker/                     Dockerfile, entrypoint.sh
modules/
  core/                     пользователь, роли, пагинация, healthcheck, CORS-middleware, админка пользователей
  auth_service/             регистрация, вход, JWT, верификация email, восстановление пароля
  product/
    models/                 Product, Category, Tag, Wallet, Transaction, Deal
    api/v1/product/         ручки объектов ИС
    api/v1/wallet/          ручки счёта
    api/v1/deal/            ручки сделок и арбитража
    admin/                  админка модерации, сделок, счетов
    utils/access.py         проверки прав доступа
    tests/                  тесты product/wallet/deal/модерации/админки
  core/tests/               тесты CORS
```

Модуль `product` написан в простом стиле: логика ручек и моделей лежит рядом в `api/v1/...` и `models/...`, без отдельных сервисов и репозиториев. Модуль `auth_service` оставлен в исходной слоистой структуре (api → services → repositories).

## Роли и доступ

Роли хранятся в `core.Role` (`Buyer`, `Author`, `Moderator`, `Admin`, `Arbitrator`) и назначаются через `core.UserRole`. Миграция `core.0003_seed_roles` создаёт роли автоматически.

Дополнительные права в API вычисляются так (свойства `User.is_moderator` и `User.is_arbitrator`):

- **Модератор** — суперпользователь или пользователь с ролью `Moderator`/`Admin`.
- **Арбитр** — суперпользователь или пользователь с ролью `Arbitrator`/`Admin`.
- **Администратор** (доступ к счетам в админке) — суперпользователь или роль `Admin`.
- Любой авторизованный пользователь может быть автором и покупателем; отдельные роли `Author`/`Buyer` для работы ручек не требуются.

Обычные пользователи после регистрации имеют `is_active=False` и активируются только после подтверждения email.

## Бизнес-процессы

### Модерация объекта ИС

1. Автор создаёт продукт — он всегда получает статус `PENDING` (на модерации) и не виден в общем каталоге.
2. Модератор видит очередь в админке (`Product` → фильтр «На модерации») или через `GET /api/product/moderation/`, одобряет (`APPROVED`) или отклоняет (`REJECTED`) с комментарием для автора через админку (кнопки-действия или карточка продукта) либо через `POST /api/product/id/{id}/moderate/`.
3. `APPROVED` продукты попадают в общий каталог `GET /api/product/all/` и доступны для покупки.
4. Если автор меняет данные (`PATCH`), файл (`PATCH .../file/`) или изображение (`PATCH .../image/`) продукта в статусе `APPROVED` или `REJECTED`, продукт снова уходит на модерацию: статус `PENDING`, комментарий и дата модерации очищаются.
5. Автор видит свои продукты и комментарии модератора в `GET /api/product/my/`.

### Покупка и эскроу

1. Покупатель пополняет счёт: `POST /api/wallet/deposit/` (учебное пополнение, без платёжного шлюза).
2. Покупатель создаёт сделку: `POST /api/deals/` с `product_id`. Сумма сразу списывается с баланса покупателя и удерживается платформой (транзакция `ESCROW_HOLD`), сделка получает статус `AWAITING_CONFIRMATION`.
3. Пока сделка в статусе `AWAITING_CONFIRMATION` или `DISPUTED`, деньги не принадлежат продавцу — они видны покупателю как «замороженные» (`frozen` в `GET /api/wallet/`).
4. Покупатель подтверждает получение: `POST /api/deals/{id}/confirm/` — деньги перечисляются автору (транзакция `PAYOUT`), статус `COMPLETED`, покупатель получает доступ к файлу продукта.
5. Либо покупатель открывает спор: `POST /api/deals/{id}/dispute/` с причиной — статус `DISPUTED`, сделка попадает в очередь арбитража.
6. Арбитр выносит решение через `POST /api/deals/{id}/resolve/` или через админку (`Deal` → карточка спора):
   - `REFUND` — деньги возвращаются покупателю (транзакция `ESCROW_REFUND`), статус `REFUNDED`, доступ к файлу не выдаётся;
   - `SELLER` — деньги перечисляются автору (транзакция `PAYOUT`), статус `RESOLVED_SELLER`, покупатель получает доступ к файлу.
7. В любом исходе арбитр обязан оставить комментарий для покупателя — он виден покупателю в сделке (`arbitrator_comment`, `arbitrator_decision`, `resolved_at`).

Доступ к файлу продукта (`GET /api/product/id/{id}/download/` и поле `file` в карточке) имеют: автор, модератор, арбитр, staff и покупатель с оплаченной сделкой (`COMPLETED` или `RESOLVED_SELLER`). Пока сделка ожидает подтверждения или находится в споре, файл покупателю недоступен.

## Модели и статусы

### Product (`modules/product/models/product.py`)

Поля: `id`, `author`, `category`, `tags` (M2M), `title`, `description`, `price`, `file`, `image` (обложка, `ImageField`), `moderation_status`, `moderation_comment`, `moderated_at`, `created_at`, `updated_at`.

Статусы модерации (`Product.ModerationStatus`):

| Значение | Подпись |
|---|---|
| `DRAFT` | Черновик |
| `PENDING` | На модерации |
| `APPROVED` | Одобрено |
| `REJECTED` | Отклонено |

### Wallet и Transaction (`modules/product/models/wallet.py`)

- `Wallet` — один на пользователя, единственное поле `balance` (`Decimal(12,2)`). Создаётся лениво.
- `Transaction` — история движения средств: `user`, `amount`, `type`, `comment`, `deal` (nullable), `created_at`. Сумма со знаком: пополнения положительные, удержание (`ESCROW_HOLD`) отрицательное.

Типы транзакций (`Transaction.Type`):

| Значение | Подпись |
|---|---|
| `DEPOSIT` | Пополнение счёта |
| `ESCROW_HOLD` | Заморозка средств по сделке |
| `ESCROW_REFUND` | Возврат средств по сделке |
| `PAYOUT` | Выплата по сделке |

### Deal (`modules/product/models/deal.py`)

Поля: `id`, `product`, `buyer`, `seller`, `amount`, `status`, `buyer_comment`, `arbitrator_decision`, `arbitrator_comment`, `resolved_by`, `resolved_at`, `created_at`, `updated_at`. Все изменения денег и статусов выполняются в транзакциях БД с блокировкой строк (`select_for_update`).

Статусы сделки (`Deal.Status`):

| Значение | Подпись | Деньги |
|---|---|---|
| `AWAITING_CONFIRMATION` | Ожидает подтверждения покупателем | Удерживаются платформой |
| `DISPUTED` | Спор (в арбитраже) | Удерживаются платформой |
| `COMPLETED` | Завершена | Ушли продавцу, доступ открыт |
| `REFUNDED` | Возврат средств покупателю | Вернулись покупателю |
| `RESOLVED_SELLER` | Спор решён в пользу автора | Ушли продавцу, доступ открыт |

Решение арбитра (`Deal.ArbitratorDecision`): `REFUND` — «Возврат покупателю», `SELLER` — «Выплата автору».

## API

### Общие правила

- Базовый URL: `/api/`. Все ответы — JSON (`Content-Type: application/json`), кроме healthcheck (`text/plain`) и скачивания файла (поток файла).
- Аутентификация: заголовок `Authorization: Bearer <access_token>` для ручек с пометкой «auth».
- Ошибки:
  - `HttpError` (`400`, `403`, `404`, `409` и др.): `{"detail": "Текст ошибки"}`.
  - `401` на защищённых ручках: `{"detail": "Unauthorized"}`.
  - `422` (ошибка валидации pydantic): `{"detail": [{"type": "...", "loc": ["body", "payload", "field"], "msg": "..."}]}`.
  - Ручки модуля авторизации (`/api/auth/...`) на часть ошибок отдают `{"error": "...", "detail": "..."}` — формат указан у конкретной ручки.
- Пагинация: query-параметры `limit` (по умолчанию `100`, минимум `1`) и `offset` (по умолчанию `0`, минимум `0`). Ответ:
  ```json
  {
    "items": [],
    "pagination": {"total_items": 0, "offset": 0, "limit": 100}
  }
  ```
- Даты — ISO 8601 (`2026-01-31T12:00:00+07:00`), суммы — строки с двумя знаками после точки (`"100.00"`).
- Слеш в конце пути важен: `/api/product/` и `/api/product/all/` — разные маршруты. Точные пути указаны ниже.

### Авторизация и пользователи

#### POST `/api/auth/register/`

Регистрация. Создаёт неактивного пользователя (`is_active=False`) и через Celery отправляет на email ссылку `${FRONTEND_URL}/verify?token=<jwt>` (токен действует 24 часа). Роль по умолчанию не выдаётся.

Тело (JSON):

| Поле | Тип | Ограничения |
|---|---|---|
| `username` | string | до 30 символов, без пробелов, только латиница/цифры/спецсимволы, не начинается и не заканчивается спецсимволом, без символов валют |
| `email` | string | корректный email, приводится к нижнему регистру |
| `password` | string | 8–128 символов, заглавная и строчная латинские буквы, цифра, спецсимвол, без символов валют |
| `confirm_password` | string | должен совпадать с `password` |

Ответы:

- `201`: `{"success": true, "message": "User successfully created"}`
- `409`: `{"error": "Email is busy", "detail": "This email already used"}` или `{"error": "Username is busy", "detail": "This username already used"}`
- `422`: ошибки валидации.

#### GET `/api/auth/register/check-email?email=...`

Проверка занятости email для формы регистрации.

- `200`: `{"message": "Email is available", "error": null, "available": true}`
- `409`: `{"message": null, "error": "Email is not available", "available": false}`
- `422`: некорректный email.

#### POST `/api/auth/verify`

Подтверждение email по токену из письма. Активирует пользователя и сразу выдаёт пару токенов.

Тело (JSON): `{"token": "<token из ссылки>"}`.

- `200`: `{"success": true, "message": "Email confirmed", "access": "...", "refresh": "...", "access_exp": "...", "refresh_exp": "..."}`
- `400`: `{"error": "Ссылка устарела"}` или `{"error": "Недействительная ссылка"}`
- `404`: `{"error": "Пользователь не найден"}`

#### POST `/api/auth/authorization`

Вход по email и паролю.

Тело (JSON): `{"email": "user@example.com", "password": "Str0ng!Pass1"}`. Email приводится к нижнему регистру; пароль проверяется по тем же правилам, что при регистрации.

- `200`: `{"success": true, "access": "...", "refresh": "...", "access_exp": "ISO-дата", "refresh_exp": "ISO-дата"}`
- `401`: `{"error": "user authorization failed", "detail": "User not exists/can`t authorization"}` (неверные данные или неподтверждённый email)
- `422`: ошибки валидации.

Access-токен живёт 15 минут, refresh — 1 день.

#### POST `/api/auth/update_tokens`

Обновление пары токенов по refresh.

Тело (JSON): `{"refresh": "<refresh_token>"}`.

- `200`: новая пара `{"success": true, "access", "refresh", "access_exp", "refresh_exp"}`. Если до истечения refresh осталось ≤ 12 часов, refresh ротируется (старый деактивируется, возвращается новый). Иначе возвращается тот же refresh.
- `400`: `{"error": "token is empty", "detail": "Refresh token is required"}`
- `401`: `{"error": "...", "detail": "..."}` (просрочен, отозван, не найден, пользователь деактивирован и т.п.)

#### POST `/api/auth/logout` (auth)

Выход: заносит access и refresh в blacklist (Redis, до истечения срока действия).

Тело (JSON): `{"refresh": "<refresh_token>"}`. Access берётся из заголовка `Authorization`.

- `200`: `{"success": true, "message": "Logout was successfully"}`
- `400`: `{"error": "invalid tokens"}` — токены от разных пользователей или уже неактуальны
- `401`: невалидный/отсутствующий access или ошибка декодирования.

#### POST `/api/auth/recovery_pass`

Восстановление пароля: генерирует новый пароль, сохраняет его и отправляет письмом.

Тело (JSON): `{"email": "user@example.com"}`.

- `200`: `{"success": true, "message": "Password sent"}`
- `400`: `{"error": "User with email <email> does not exist"}`
- `422`: некорректный email.

#### GET `/api/auth/me/` (auth)

Текущий пользователь и его права.

Ответ `200`:

```json
{
  "id": 1,
  "username": "author",
  "email": "author@example.com",
  "photo": "/media/users/photos/2026/01/01/photo.jpg",
  "average_rating": 0.0,
  "roles": ["Moderator"],
  "is_moderator": true,
  "is_arbitrator": false
}
```

`photo` — `null`, если фото нет. `roles` — список названий ролей из `UserRole`.

### Объекты ИС

#### GET `/api/product/all/`

Публичный каталог одобренных продуктов (`APPROVED`), новые сверху. Краткие карточки, в том числе с `image` для обложки.

Query-параметры фильтрации (все необязательны):

| Параметр | Описание |
|---|---|
| `search` | Поиск по подстроке в названии (`icontains`) |
| `category_id` | ID категории |
| `author_id` | ID автора |
| `price_min` | Цена от (включительно) |
| `price_max` | Цена до (включительно) |
| `tag_id` | ID тега |
| `limit`, `offset` | Пагинация |

Ответ `200` — пагинированный список кратких карточек:

```json
{
  "items": [
    {
      "id": 1,
      "title": "Курс Python",
      "price": "250.50",
      "image": "/media/products/images/2026/01/01/cover.png",
      "category": {"id": 2, "name": "Курсы", "slug": "kursy", "parent_id": null},
      "author": {"id": 3, "username": "author", "average_rating": 0.0, "photo": null}
    }
  ],
  "pagination": {"total_items": 1, "offset": 0, "limit": 100}
}
```

#### GET `/api/product/id/{id}/`

Полная карточка продукта. Аутентификация необязательна: если передан валидный `Authorization: Bearer ...`, учитываются права пользователя.

Видимость: `APPROVED` видят все; остальные статусы — только автор, модератор, арбитр и staff; для остальных `404` `{"detail": "Продукт не найден"}`.

Ответ `200` (пример полей):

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

Поле `file` — URL файла или `null`, если файла нет либо у пользователя нет к нему доступа (см. правила доступа в разделе [Бизнес-процессы](#бизнес-процессы)). Поле `image` — URL изображения-обложки или `null`, если изображения нет; оно не скрывается по правам и доступно всем, кто видит карточку (включая каталог для `APPROVED`). URL относительный — если он приходит, к нему нужно подставить адрес бэкенда.

#### GET `/api/product/categories/`

Справочник категорий (публично), отсортирован по названию.

Ответ `200`: массив `{"id", "name", "slug", "parent_id"}`.

#### GET `/api/product/tags/`

Справочник тегов (публично), отсортирован по названию.

Ответ `200`: массив `{"id", "name"}`.

#### POST `/api/product/` (auth)

Создание объекта ИС. Всегда создаётся в статусе `PENDING`. Автор — текущий пользователь.

Формат тела: **`multipart/form-data`** (из-за загрузки файла).

| Поле | Тип | Обязательно | Описание |
|---|---|---|---|
| `title` | string | да | 1–255 символов |
| `description` | string | да | непустое описание |
| `price` | decimal | да | > 0, максимум 10 цифр, 2 знака после точки |
| `category_id` | int | да | ID существующей категории |
| `tags` | int | нет | ID тегов; в multipart поле можно передавать несколько раз (`tags=1` и `tags=2`). Пусто — без тегов |
| `file` | файл | нет | Прикрепляемый файл ИС |
| `image` | файл-изображение | нет | Изображение-обложка (PNG/JPEG и др. форматы Pillow) |

Ответ `200` — полная карточка созданного продукта (`moderation_status: "PENDING"`, `file` доступен автору, `image` — URL обложки).

Ошибки: `400` `{"detail": "Категория не найдена"}`, `400` `{"detail": "Некоторые теги не найдены"}`, `400` `{"detail": "Файл не является изображением"}` (невалидный `image`, продукт не создаётся), `401`, `422`.

#### PATCH `/api/product/{id}/` (auth)

Редактирование продукта. Только автор (`403` `{"detail": "Вы не являетесь автором этого продукта"}`), иначе `404` `{"detail": "Продукт не найден"}`.

Тело (JSON), все поля необязательны:

| Поле | Тип | Описание |
|---|---|---|
| `title` | string | 1–255 символов |
| `description` | string | непустое |
| `price` | decimal | > 0, до 10 цифр, 2 знака |
| `category_id` | int | ID категории |
| `tags` | int[] | Полная замена списка тегов (пустой массив очищает теги) |

Если передано хотя бы одно поле и продукт был в статусе `APPROVED` или `REJECTED`, он переводится в `PENDING`, `moderation_comment` и `moderated_at` очищаются. Изменение продукта в `PENDING` оставляет его в `PENDING`.

Ответ `200` — полная карточка. Ошибки: `400` `"Категория не найдена"` / `"Некоторые теги не найдены"`, `401`, `403`, `404`, `422`.

#### PATCH `/api/product/{id}/file/` (auth)

Замена файла продукта. Только автор (`403`/`404` аналогично). Тело **`multipart/form-data`** с обязательным полем `file`.

Если продукт был `APPROVED` или `REJECTED` — снова уходит на модерацию (`PENDING`). Ответ `200` — полная карточка. Ошибки: `401`, `403`, `404`, `422` (файл не передан).

#### PATCH `/api/product/{id}/image/` (auth)

Замена изображения-обложки продукта. Только автор (`403`/`404` аналогично). Тело **`multipart/form-data`** с обязательным полем `image`.

Файл проверяется Pillow: если это не изображение — `400` `{"detail": "Файл не является изображением"}`, изображение не меняется. Если продукт был `APPROVED` или `REJECTED` — снова уходит на модерацию (`PENDING`).

Ответ `200` — полная карточка с новым `image`. Ошибки: `400` (не изображение), `401`, `403`, `404`, `422` (изображение не передано).

#### DELETE `/api/product/{id}/` (auth)

Удаление продукта. Только автор.

- `200`: `{"success": true, "message": "Продукт успешно удален"}`
- `400`: `{"detail": "Нельзя удалить продукт, по которому уже есть сделки"}`
- `403`: `{"detail": "Вы не являетесь автором этого продукта"}`
- `404`: `{"detail": "Продукт не найден"}`

#### GET `/api/product/my/` (auth)

Список продуктов текущего автора (все статусы), новые сверху, пагинирован.

Query: `limit`, `offset`, необязательный `moderation_status` (`PENDING`/`APPROVED`/`REJECTED`/`DRAFT`) для фильтра.

Ответ `200`: пагинированный список полных карточек (как в `GET /api/product/id/{id}/`, включая `moderation_comment` и `moderated_at`).

#### GET `/api/product/moderation/` (auth, модератор)

Очередь модерации для интерфейса модератора; новые сверху, пагинирован.

Доступ: `is_moderator` (суперпользователь, роль `Moderator`/`Admin`), иначе `403` `{"detail": "Недостаточно прав: требуется роль модератора"}`.

Query: `limit`, `offset`, `moderation_status` (по умолчанию `PENDING`; пустое значение или `moderation_status=` — без фильтра по статусу).

Ответ `200`: пагинированный список полных карточек.

#### POST `/api/product/id/{id}/moderate/` (auth, модератор)

Решение модератора по продукту.

Тело (JSON): `{"moderation_status": "APPROVED" | "REJECTED", "comment": "Причина (обязательна для REJECTED)"}`.

- `200`: полная карточка продукта; выставляются статус, комментарий (обрезается по краям) и `moderated_at`.
- `400`: `{"detail": "При отклонении нужно указать причину"}` при `REJECTED` с пустым комментарием
- `403`: `{"detail": "Недостаточно прав: требуется роль модератора"}`
- `404`: `{"detail": "Продукт не найден"}`
- `422`: неверный статус или отсутствует поле.

#### GET `/api/product/id/{id}/download/` (auth)

Скачивание файла продукта.

Доступ: продукт должен быть виден пользователю (`APPROVED` или пользователь — автор/модератор/арбитр/staff), у продукта должен быть файл, и пользователь должен иметь право на файл (автор, модератор, арбитр, staff или покупатель со сделкой в статусе `COMPLETED`/`RESOLVED_SELLER`).

- `200`: поток файла (`Content-Disposition: attachment; filename="..."`)
- `403`: `{"detail": "Нет доступа к файлу продукта"}`
- `404`: `{"detail": "Продукт не найден"}` или `{"detail": "У продукта нет файла"}`
- `401`: неавторизован.

### Счёт и транзакции

Все ручки требуют авторизации. Валюта — внутренняя валюта платформы (абстрактные единицы).

#### GET `/api/wallet/` (auth)

Баланс и замороженные средства.

Ответ `200`:

```json
{"balance": "900.00", "frozen": "100.00"}
```

- `balance` — доступный баланс пользователя;
- `frozen` — сумма активных сделок пользователя как покупателя (`AWAITING_CONFIRMATION` и `DISPUTED`), деньги по которым удерживаются платформой. Счёт в `balance` уже не входит (списан при покупке).

#### POST `/api/wallet/deposit/` (auth)

Пополнение счёта (учебное, без платёжного шлюза). В одной транзакции БД увеличивает баланс и создаёт запись `DEPOSIT`.

Тело (JSON): `{"amount": "500.00"}` — decimal > 0, максимум 12 цифр, 2 знака после точки.

Ответ `200`: `{"balance": "...", "frozen": "..."}` (как `GET /api/wallet/`). Ошибки: `401`, `422` (сумма ≤ 0 или неверный формат).

#### GET `/api/wallet/transactions/` (auth)

История операций пользователя, новые сверху, пагинирована (`limit`, `offset`).

Ответ `200`:

```json
{
  "items": [
    {
      "id": 10,
      "type": "ESCROW_HOLD",
      "type_display": "Заморозка средств по сделке",
      "amount": "-100.00",
      "comment": "Покупка «Курс Python»",
      "deal_id": 5,
      "created_at": "2026-01-01T12:00:00+07:00"
    }
  ],
  "pagination": {"total_items": 1, "offset": 0, "limit": 100}
}
```

`amount` со знаком: положительный — поступление, отрицательный — списание. `deal_id` — `null`, если операция не связана со сделкой (например, `DEPOSIT`).

### Сделки и арбитраж

Все ручки требуют авторизации.

#### POST `/api/deals/`

Покупка объекта ИС. Создаёт сделку и удерживает деньги покупателя (эскроу).

Тело (JSON): `{"product_id": 1}`.

Проверки и ошибки:

- `404`: `{"detail": "Продукт не найден"}`
- `400`: `{"detail": "Продукт недоступен для покупки"}` — продукт не в статусе `APPROVED`
- `400`: `{"detail": "Нельзя купить собственный продукт"}`
- `400`: `{"detail": "Вы уже купили этот продукт или сделка по нему уже идёт"}` — есть активная или оплаченная сделка этого покупателя по продукту
- `400`: `{"detail": "Недостаточно средств на счёте"}`
- `422`: не передан `product_id`.

Ответ `201` — сделка (`DealSchema`):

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

#### GET `/api/deals/` (auth)

Список сделок пользователя, новые сверху, пагинирован.

Query:

| Параметр | Описание |
|---|---|
| `role` | `buyer` — только покупки, `seller` — только продажи; не указан — все сделки, где пользователь покупатель или продавец |
| `status` | Фильтр по статусу (`AWAITING_CONFIRMATION`, `DISPUTED`, `COMPLETED`, `REFUNDED`, `RESOLVED_SELLER`) |
| `limit`, `offset` | Пагинация |

Ответ `200`: пагинированный список `DealSchema`. Некорректный `role` → `422`.

#### GET `/api/deals/disputes/` (auth, арбитр)

Очередь споров для арбитра: только сделки в статусе `DISPUTED`, сначала старые (`created_at`, `id` по возрастанию), пагинирована.

Доступ: `is_arbitrator` (суперпользователь, роль `Arbitrator`/`Admin`), иначе `403` `{"detail": "Недостаточно прав: требуется роль арбитра"}`.

Ответ `200`: пагинированный список `DealSchema`.

#### GET `/api/deals/{id}/` (auth)

Карточка сделки. Доступна покупателю, продавцу, а также модератору, арбитру и staff.

- `200`: `DealSchema`
- `403`: `{"detail": "Нет доступа к сделке"}`
- `404`: `{"detail": "Сделка не найдена"}`

#### POST `/api/deals/{id}/confirm/` (auth, покупатель)

Покупатель подтверждает получение. Только из статуса `AWAITING_CONFIRMATION`: деньги уходят продавцу (`PAYOUT`), статус `COMPLETED`, покупатель получает доступ к файлу.

- `200`: `DealSchema` обновлённой сделки
- `400`: `{"detail": "Подтвердить можно только сделку, ожидающую подтверждения"}`
- `403`: `{"detail": "Подтвердить сделку может только покупатель"}` (или нет доступа к сделке)
- `404`: `{"detail": "Сделка не найдена"}`

#### POST `/api/deals/{id}/dispute/` (auth, покупатель)

Покупатель открывает спор. Только из статуса `AWAITING_CONFIRMATION`; сделка переходит в `DISPUTED`, деньги остаются у платформы.

Тело (JSON): `{"comment": "Причина спора"}` (непустая строка после обрезки пробелов).

- `200`: `DealSchema` обновлённой сделки (`status: "DISPUTED"`, `buyer_comment` заполнен)
- `400`: `{"detail": "Нужно указать причину спора"}` или `{"detail": "Открыть спор можно только по сделке, ожидающей подтверждения"}`
- `403`: `{"detail": "Открыть спор может только покупатель"}` (или нет доступа к сделке)
- `404`: `{"detail": "Сделка не найдена"}`

#### POST `/api/deals/{id}/resolve/` (auth, арбитр)

Решение арбитра по спору. Только из статуса `DISPUTED`. В зависимости от решения деньги возвращаются покупателю (`REFUND`, статус `REFUNDED`) или перечисляются автору (`SELLER`, статус `RESOLVED_SELLER`). Комментарий обязателен и сохраняется в `arbitrator_comment`; фиксируются `arbitrator_decision`, `resolved_by`, `resolved_at`.

Тело (JSON): `{"decision": "REFUND" | "SELLER", "comment": "Комментарий покупателю"}`.

- `200`: `DealSchema` обновлённой сделки
- `400`: `{"detail": "Нужно указать комментарий для покупателя"}`, `{"detail": "Решение можно вынести только по спору"}` или `{"detail": "Некорректное решение арбитра"}`
- `403`: `{"detail": "Недостаточно прав: требуется роль арбитра"}` (или нет доступа к сделке)
- `404`: `{"detail": "Сделка не найдена"}`
- `422`: неверное значение `decision` или отсутствует поле.

### Служебные

#### GET `/api/health/`

Проверка живости сервиса (используется healthcheck Docker).

Ответ `200`: `OK` (`text/plain`).

### Документация OpenAPI

- `/api/openapi.json` — схема API в формате OpenAPI 3.
- `/api/docs` — Swagger UI (генерируется django-ninja автоматически).

## Django Admin

Доступ в админку (`/admin/`) требует `is_active=True` и `is_staff=True`. Для ролей настроены ограничения через `RoleAdminMixin`:

| Раздел | Кто видит | Возможности |
|---|---|---|
| Пользователи (`core.User`), роли (`core.Role`, `core.UserRole`) | staff / суперпользователь | Стандартная админка: создание пользователей, назначение ролей через инлайн в карточке пользователя |
| Категории и теги (`Category`, `Tag`) | staff / суперпользователь | Стандартное управление справочниками |
| Объекты ИС (`Product`) | суперпользователь, роли `Moderator`, `Admin` | Фильтр по статусу, поиск, редактирование, кнопки «Одобрить» / «Отклонить» (массовые действия), форма не даёт отклонить продукт без комментария |
| Сделки (`Deal`) | суперпользователь, роли `Arbitrator`, `Admin` | Только просмотр и вынесение решения по спорам: в карточке видны покупатель, продавец, сумма, статус, комментарий покупателя; при статусе `DISPUTED` доступны поля «Решение арбитра» и «Комментарий арбитра», сохранение с решением проводит выплату/возврат и требует комментарий |
| Счета (`Wallet`) и транзакции (`Transaction`) | суперпользователь, роль `Admin` | Только просмотр, без добавления и удаления |

Как назначить модератора или арбитра:

1. Создайте пользователя в админке (или он регистрируется сам и подтверждает email) и включите `is_staff`.
2. В карточке пользователя в инлайне «связи пользователей с ролями» добавьте роль `Moderator` и/или `Arbitrator` (`Admin` даёт права всех трёх и доступ к счетам).
3. Для роли `Moderator` пользователь видит раздел «интеллектуальная собственность»; для `Arbitrator` — раздел «сделки».

Суперпользователь (`createsuperuser`) видит и может всё.

## Тестирование

Тесты покрывают все ручки и их основные сценарии ошибок: авторизацию/регистрацию/токены, каталог и фильтры, создание/редактирование/удаление продуктов (включая multipart), права доступа и скачивание файла, модерацию, счёт и транзакции, полный цикл сделки (покупка → подтверждение / спор → арбитраж с обоими решениями), админку по ролям, CORS.

Запуск:

```bash
docker compose exec -T backend python manage.py test --noinput -v 1
```

Точечный запуск модуля:

```bash
docker compose exec -T backend python manage.py test modules.product.tests --noinput -v 2
docker compose exec -T backend python manage.py test modules.auth_service.tests --noinput -v 2
docker compose exec -T backend python manage.py test modules.core.tests --noinput -v 2
```

В тестовом режиме (`test` в аргументах) автоматически включаются LocMem-кеши вместо Redis, быстрый MD5-хэшер паролей и тестовая БД `test_db`; медиафайлы пишутся во временный каталог и не засоряют `backend/media`.

## Развёртывание и продакшен

- **MEDIA_ROOT**: в Dockerfile объявлен `VOLUME /opt/media`, который перекрывает bind-монтирование `.:/opt`. Поэтому файлы, загруженные через API, лежат в анонимном volume контейнера, а не в `backend/media` на хосте. Для продакшена используйте отдельный shared volume (или S3-совместимое хранилище) и не полагайтесь на локальную папку `backend/media`.
- **Статика**: собирается `collectstatic` при старте, раздаётся WhiteNoise. При `DEBUG=False` файлы из `MEDIA_URL` Django не раздаёт — для продакшена отдайте медиа через nginx/S3 или отдельный прокси.
- **DEBUG**: в `.env` `DJANGO_DEBUG=False`; при этом OpenAPI/Swagger доступны по `/api/openapi.json` и `/api/docs`.
- **CORS**: задайте `CORS_ALLOWED_ORIGINS` (через запятую) с Origin фронтенда, например `https://market.example.com`. По умолчанию разрешены `http://localhost:4200` и `http://127.0.0.1:4200`. Cookies не используются (только Bearer-токены).
- **Секреты**: не коммитьте `.env`; в документации приведены только имена переменных.
- **Почта**: при `EMAIL_TEST_MODE=True` письма печатаются в консоль контейнера (удобно для локальной разработки); для реальной отправки укажите Gmail SMTP-переменные и запустите `celery`.
- **Celery**: контейнер `celery` обрабатывает задачи отправки писем; без него письма подтверждения и восстановления пароля не уйдут.
- **Пополнение счёта**: `POST /api/wallet/deposit/` — учебное, без платёжного шлюза; перед продом подключите платёжного провайдера и вебхук, оставив модель транзакций и эскроу без изменений.
