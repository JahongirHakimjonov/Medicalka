# Mini Social Network API

Backend мини-социальной сети: пользователи, публикации, комментарии, лайки,
JWT-аутентификация, верификация email и фоновая очистка устаревших данных.

Стек:

- [FastAPI](https://fastapi.tiangolo.com/) + [uvicorn](https://www.uvicorn.org/) — веб-фреймворк и ASGI-сервер
- [PostgreSQL](https://www.postgresql.org/) + [SQLAlchemy 2.0 (async)](https://www.sqlalchemy.org/) + [Alembic](https://alembic.sqlalchemy.org/) — БД, ORM, миграции
- [Celery](https://docs.celeryq.dev/) + [Redis](https://redis.io/) — брокер и фоновые/периодические задачи
- [PyJWT](https://pyjwt.readthedocs.io/) + [bcrypt](https://pypi.org/project/bcrypt/) — токены и хэширование паролей
- [uv](https://docs.astral.sh/uv/), [ruff](https://docs.astral.sh/ruff/), [mypy (strict)](https://mypy-lang.org/), [pytest](https://docs.pytest.org/), [pre-commit](https://pre-commit.com/), [Task](https://taskfile.dev/) — инструменты разработки
- Docker + docker-compose, GitHub Actions CI

## Быстрый старт (Docker)

```bash
cp .env.example .env
docker compose up --build -d web celery_worker celery_beat
```

Поднимутся сервисы: `web` (API, миграции применяются автоматически при старте),
`postgres`, `redis`, `celery_worker`, `celery_beat`.

- API: http://localhost:8001/api
- Swagger UI: http://localhost:8001/docs (доступен при `DEBUG=true`)
- OpenAPI-схема: http://localhost:8001/openapi.json

## Примеры запросов

Регистрация:

```bash
curl -X POST http://localhost:8001/api/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"email": "michael@example.com", "username": "michael", "full_name": "Michael Scott", "password": "password123"}'
```

Подтверждение email — реальный SMTP не подключён, ссылка с токеном пишется в лог приложения:

```bash
docker compose logs web | grep "Verification email"
curl "http://localhost:8001/api/auth/verify-email?token=<TOKEN_ИЗ_ЛОГА>"
```

Логин и работа с публикациями:

```bash
TOKEN=$(curl -s -X POST http://localhost:8001/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email": "michael@example.com", "password": "password123"}' | python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')

# текущий пользователь
curl http://localhost:8001/api/auth/me -H "Authorization: Bearer $TOKEN"

# создать публикацию (только верифицированный пользователь)
curl -X POST http://localhost:8001/api/posts \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"title": "hello world", "content": "i love rust"}'

# список с пагинацией, поиском и фильтром по дате
curl "http://localhost:8001/api/posts?page=1&page_size=10&search=rust&date_from=2026-01-01T00:00:00Z"

# комментарий, лайк (лайкать чужие посты могут и неверифицированные)
curl -X POST http://localhost:8001/api/posts/<POST_ID>/comments \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{"content": "Nice!"}'
curl -X POST http://localhost:8001/api/posts/<POST_ID>/like -H "Authorization: Bearer $TOKEN"

# общий список пользователей и их публикаций с лайками
curl "http://localhost:8001/api/feed?page=1&page_size=10"
```

Техническая админ-ручка очистки (та же логика периодически выполняется Celery-воркером):

```bash
curl -X POST http://localhost:8001/api/admin/cleanup-unverified-users \
  -H "X-Admin-Token: $ADMIN_TOKEN"
```

## Эндпоинты

| Метод | Путь | Описание | Доступ |
|---|---|---|---|
| POST | `/api/auth/register` | Регистрация (`is_verified=false`) | публичный |
| POST | `/api/auth/login` | JWT access-токен | публичный (rate limit) |
| GET | `/api/auth/me` | Текущий пользователь | по токену |
| GET | `/api/auth/verify-email?token=` | Подтверждение email | публичный |
| POST | `/api/auth/resend-verification` | Повторная ссылка подтверждения | по токену |
| PATCH | `/api/users/me` | Редактирование профиля | по токену |
| GET | `/api/posts` | Список: пагинация, `search`, `date_from/date_to` | публичный |
| POST | `/api/posts` | Создание публикации | верифицированный |
| GET | `/api/posts/{id}` | Публикация с комментариями и лайками | публичный |
| PATCH / DELETE | `/api/posts/{id}` | Редактирование / удаление | только автор |
| GET / POST | `/api/posts/{id}/comments` | Комментарии | чтение публичное, создание — верифицированный |
| DELETE | `/api/posts/{post_id}/comments/{comment_id}` | Удаление комментария | только автор комментария |
| POST / DELETE | `/api/posts/{id}/like` | Лайк / снятие лайка | любой аутентифицированный, кроме автора; один раз |
| GET | `/api/feed` | Пользователи с публикациями и лайками | публичный |
| POST | `/api/admin/cleanup-unverified-users` | Очистка неверифицированных | заголовок `X-Admin-Token` |

Коды ошибок: 401 — нет/невалидный токен, 403 — нет прав (не автор, не верифицирован,
свой пост), 404 — не найдено, 409 — конфликт (дубликат email/username/лайка),
422 — ошибки валидации тела/параметров, 429 — превышен лимит попыток входа.

## Фоновые задачи (Celery + Redis)

- `tasks.cleanup.cleanup_unverified_users` — периодически (каждые `CLEANUP_INTERVAL_SECONDS`,
  по умолчанию час) удаляет пользователей с `is_verified=false` старше
  `UNVERIFIED_USER_TTL_HOURS` (по умолчанию 24 ч). Запускается Celery beat, выполняется воркером.
- `tasks.cleanup.cleanup_old_posts` — опциональный TTL публикаций: включается переменной
  `POST_TTL_DAYS` (по умолчанию выключен).

```bash
docker compose logs celery_worker celery_beat
```

## Локальная разработка (без Docker для приложения)

```bash
# зависимости
uv sync --all-groups

# Postgres и Redis из compose (Postgres публикуется на localhost:33432)
docker compose up -d --wait postgres redis

# в .env: POSTGRES_HOST=localhost, POSTGRES_PORT=33432, REDIS_HOST=localhost
ENV=local uv run alembic upgrade head   # из каталога src: cd src && uv run alembic upgrade head
uv run fastapi dev src/dev.py
```

Либо через Task: `task init`, затем `task run`.

## Тесты

```bash
docker compose up -d --wait postgres-test   # Postgres для тестов на localhost:25439
task test                                   # или: ENV=test uv run pytest -vv
```

Покрыто: регистрация (успех, дубликаты email/username, валидация), логин
(успех/ошибки), защищённые эндпоинты с валидным/невалидным/отсутствующим токеном,
права доступа (неверифицированный не создаёт посты/комментарии, только автор
редактирует/удаляет), лайки (нельзя свой пост, нельзя дважды, неверифицированный
может лайкать), верификация email (успех/просрочка/повторная отправка), очистка
устаревших пользователей (функция + админ-ручка), пагинация/поиск/фильтры, `/feed`.

## Качество кода

```bash
task lint        # ruff check + format --check
task format      # автоформатирование
task typecheck   # mypy (strict)
task all         # format + deptry + typecheck + тесты с покрытием
task pre-commit  # pre-commit хуки
```

CI (GitHub Actions, `.github/workflows/ci.yml`): ruff → mypy → pytest (с Postgres) → сборка Docker-образа.

## Структура проекта

```
├── deployments/compose/backend/   # Dockerfile, entrypoint, start-скрипты (web, celery worker/beat)
├── docker-compose.yml             # web + postgres + redis + celery_worker + celery_beat (+ postgres-test)
├── src/
│   ├── api/
│   │   ├── api_v1/                # обработчики: auth, users, posts (+comments, +likes), feed, admin
│   │   ├── dependencies.py        # get_current_user / get_verified_user (JWT, HTTPBearer)
│   │   └── router.py              # сборка роутеров
│   ├── core/                      # settings, security (JWT/bcrypt), celery_app, exceptions, логирование
│   ├── db/
│   │   ├── crud/                  # слой доступа к данным (user, post, comment, like, verification)
│   │   ├── migrations/            # alembic
│   │   └── models/                # User, Post, Comment, Like, EmailVerificationToken
│   ├── schemas/                   # Pydantic DTO с валидацией из ТЗ
│   ├── services/                  # email (лог-заглушка), rate limit (Redis)
│   └── tasks/                     # Celery-задачи очистки
└── tests/                         # pytest (изоляция транзакцией на каждый тест)
```

## Переменные окружения

См. `.env.example` — там же комментарии. Ключевые: `JWT_SECRET`,
`ACCESS_TOKEN_EXPIRE_MINUTES`, `VERIFICATION_TOKEN_EXPIRE_HOURS`,
`UNVERIFIED_USER_TTL_HOURS`, `CLEANUP_INTERVAL_SECONDS`, `POST_TTL_DAYS`,
`ADMIN_TOKEN`, `LOGIN_RATE_LIMIT_*`, `POSTGRES_*`, `REDIS_*`.

## Реализованные бонусы

- CI (GitHub Actions): линтер, типизация, тесты, сборка образа
- pre-commit-хуки (format, lint, typecheck, tests)
- Celery beat: периодическая очистка неверифицированных пользователей + TTL публикаций
- Rate limiting на логине (Redis, fail-open, настраивается через env)
- Дополнительные тесты: права доступа, лайки, верификация и очистка
- Multi-stage Docker-сборка (uv, отдельный слой зависимостей)
- Автогенерируемая документация OpenAPI/Swagger (`/docs`)

Не реализовано (осознанно, вне рамок): реальная отправка писем по SMTP
(вместо этого лог-заглушка в `src/services/email.py`), refresh-токены.
