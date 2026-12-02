# Подключение React к TravelBook

## Запуск backend на компьютере Ксюши

1. Получите копию ветки `backend`, в которой есть авторизация. Откройте корень TravelBook в PowerShell. Установите Python 3.14 и Microsoft ODBC Driver 18 for SQL Server.
2. В своём экземпляре SQL Server создайте отдельную пустую базу `TravelBook`, если её ещё нет. Используйте аутентификацию Windows. Для миграций нужны схема по умолчанию `dbo`, доступ к метаданным и права создания таблиц. Подробности есть в [README](../README.md#развёртывание-базы-для-ксюши-и-вики).
3. Создайте виртуальное окружение. Если локального `.env` ещё нет, скопируйте шаблон настроек:

```powershell
python -m venv backend/.venv
& backend/.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
& backend/.venv/Scripts/python.exe -c "import secrets; print(secrets.token_hex(32))"
```

Скопируйте сгенерированный ключ в `AUTH_JWT_SECRET` в корневом `.env`. В `DATABASE_URL` замените `YOUR_INSTANCE` своим именем экземпляра SQL Server. Если SQL Server работает на экземпляре по умолчанию, сформируйте URL с `SERVER=localhost` по [инструкции в README](../README.md#локальное-подключение-к-базе-данных). Для локального HTTP оставьте `AUTH_ENV=local`. Храните `.env` на своём компьютере.

4. Примените миграции, заполните справочники и запустите API:

```powershell
& backend/.venv/Scripts/python.exe -m alembic -c backend/alembic.ini upgrade head
& backend/.venv/Scripts/python.exe backend/seed_data.py
& backend/.venv/Scripts/python.exe -m uvicorn main:app --app-dir backend --host 127.0.0.1 --port 8000
```

| Назначение | Адрес |
| --- | --- |
| Сервер | `http://127.0.0.1:8000` |
| Базовый путь прикладных API | `http://127.0.0.1:8000/api/v1` |
| Swagger UI | `http://127.0.0.1:8000/docs` |
| OpenAPI JSON | `http://127.0.0.1:8000/openapi.json` |
| Проверка SQL Server | `http://127.0.0.1:8000/health/db` |

Проверка базы должна вернуть HTTP 200 и `{"status":"ok"}`. Для теста в Swagger нажмите **Try it out**, задайте `x-csrf-protection` равным `1` на маршрутах входа, обновления и выхода. Полученный при входе access JWT вставьте в **Authorize**, затем выполните `GET /api/v1/users/me`.

## Реализованные маршруты

| Метод и путь | Успех | Вход |
| --- | --- | --- |
| `GET /` | `200 {"message":"TravelBook API"}` | — |
| `GET /health` | `200 {"status":"ok"}` | — |
| `GET /health/db` | `200 {"status":"ok"}`. При недоступной базе возвращает `503 {"status":"unavailable"}`. | — |
| `POST /api/v1/auth/register` | `201 User` | JSON с email, паролем и именем |
| `POST /api/v1/auth/login` | `200 TokenResponse` и refresh-cookie | JSON с email и паролем, заголовок CSRF |
| `POST /api/v1/auth/refresh` | `200 TokenResponse` и новая refresh-cookie | Действующая refresh-cookie, заголовок CSRF, без тела |
| `POST /api/v1/auth/logout` | `204`, отзыв сессии и удаление cookie | Refresh-cookie при наличии, заголовок CSRF, без тела |
| `GET /api/v1/users/me` | `200 User` | `Authorization: Bearer <access_token>` |

Документационные маршруты FastAPI также доступны. `GET /docs` открывает Swagger UI, `GET /redoc` — ReDoc, `GET /openapi.json` — описание OpenAPI. `GET /docs/oauth2-redirect` служит внутренней страницей Swagger UI.

## Запланированные маршруты

Все пути ниже имеют префикс `/api/v1`. Методы, поля и права каждого маршрута указаны в [контракте API](API_CONTRACT.md). Начальные записи в SQL Server пока доступны через базу, а маршруты справочников запланированы.

| Функция | Пути |
| --- | --- |
| Справочники | `/countries`, `/countries/{country_id}`, `/cities`, `/cities/{city_id}`, `/expense-categories` |
| Каталог и поиск | `/attractions`, `/attractions/{attraction_id}` |
| Избранное | `/favorites`, `/favorites/{attraction_id}` |
| Оценки и отзывы | `/attractions/{attraction_id}/reviews`, `/reviews/{review_id}` |
| Путешествия и поиск | `/trips`, `/trips/{trip_id}` |
| Фотографии | Под `/trips/{trip_id}` доступны в плане `/photos`, `/photos/{photo_id}`, `/photos/{photo_id}/content` |
| План по дням | Под `/trips/{trip_id}` запланированы `/plan-items` и `/plan-items/{item_id}` |
| Список вещей | Под `/trips/{trip_id}` запланированы `/packing-items` и `/packing-items/{item_id}` |
| Расходы | Под `/trips/{trip_id}` запланированы `/expenses`, `/expenses/{expense_id}` и `/expense-summary` |
| Статистика и отсчёт | `/users/me/visit-stats`, `/trips/{trip_id}/countdown` |

## Последовательность авторизации

1. **Регистрация.** Отправьте JSON на `POST /api/v1/auth/register`. Пароль должен содержать 8–128 символов. Роль назначает сервер. Ответ `201` содержит профиль.

```json
{"email":"tester@example.com","password":"example-password-123","display_name":"Ксюша"}
```

```json
{"id":"42","email":"tester@example.com","display_name":"Ксюша","role":"user","created_at":"2026-12-02T09:00:00Z"}
```

2. **Вход.** Отправьте JSON на `POST /api/v1/auth/login` с `Content-Type: application/json`, `X-CSRF-Protection: 1` и `credentials: "include"`. Браузер сохранит refresh-cookie. Храните access JWT в памяти приложения.

```json
{"email":"tester@example.com","password":"example-password-123"}
```

```json
{"access_token":"<access-jwt>","token_type":"bearer","expires_in":900}
```

3. **Текущий пользователь.** Вызовите `GET /api/v1/users/me` с `Authorization: Bearer <access-jwt>`. Успешный ответ имеет тот же формат профиля, что и при регистрации.
4. **Обновление.** После перезагрузки страницы или при истечении access JWT вызовите `POST /api/v1/auth/refresh` с `credentials: "include"` и `X-CSRF-Protection: 1`. Тело запроса отсутствует. Ответ имеет формат входа, браузер получает новую cookie. Используйте один выполняющийся refresh на вкладку и координируйте его между вкладками. Повторное предъявление старого refresh-токена отзывает всю сессию. При `401` от refresh очистите состояние и покажите форму входа.
5. **Выход.** Вызовите `POST /api/v1/auth/logout` с теми же cookie и CSRF-настройками, без тела. После `204` очистите JWT из памяти. Тело ответа отсутствует, поэтому вызывать `response.json()` не нужно.

Пример HTTP 422 при неверных данных:

```json
{"error":{"code":"validation_error","message":"Invalid request data","fields":{"body.email":"value_error"}}}
```

Занятый email даёт `409`, неверные данные входа или истёкшая сессия — `401`, отклонённая CSRF-проверка — `403`. При `429` используйте `Retry-After` как задержку повторной попытки в секундах.

## React и CORS

Для Vite укажите `VITE_API_BASE_URL=http://127.0.0.1:8000` в переменных frontend. Если frontend открыт на `localhost`, используйте `http://localhost:8000`. Для React на порту 3000 укажите этот же адрес API в настройках используемого сборщика. Хост и протокол должны совпадать у frontend и backend, чтобы браузер отправлял `SameSite=Strict` cookie. Порты могут отличаться.

```javascript
const api = import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000";

async function request(path, { method = "GET", data, token, cookie = false } = {}) {
  const headers = {};
  if (data !== undefined) headers["Content-Type"] = "application/json";
  if (token) headers.Authorization = `Bearer ${token}`;
  if (cookie) headers["X-CSRF-Protection"] = "1";

  const response = await fetch(`${api}/api/v1${path}`, {
    method,
    headers,
    credentials: cookie ? "include" : "omit",
    body: data === undefined ? undefined : JSON.stringify(data),
  });
  if (response.status === 204) return;
  const payload = await response.json();
  if (!response.ok) {
    throw Object.assign(new Error(payload.error?.message), {
      status: response.status,
      code: payload.error?.code,
      retryAfter: response.headers.get("Retry-After"),
    });
  }
  return payload;
}

const session = await request("/auth/login", {
  method: "POST",
  data: { email, password },
  cookie: true,
});
const profile = await request("/users/me", { token: session.access_token });
// Refresh and logout use { method: "POST", cookie: true }.
```

Backend считывает `AUTH_ALLOWED_ORIGINS` из корневого `.env`. Значения для локальной разработки:

```dotenv
AUTH_ENV=local
AUTH_ALLOWED_ORIGINS=http://127.0.0.1:8000,http://127.0.0.1:5173,http://127.0.0.1:3000,http://localhost:8000,http://localhost:5173,http://localhost:3000
```

- Список задаётся точными origins без пути и завершающего слеша. Порт 8000 включён для Swagger и его CSRF-проверки. После редактирования `.env` перезапустите backend.
- Для указанных origins разрешены запросы с cookie, методы GET и POST, заголовки `Authorization`, `Content-Type` и `X-CSRF-Protection`. Preflight `OPTIONS` обрабатывает middleware. JavaScript может прочитать `Retry-After`. Refresh-cookie обслуживает браузер.
- Если API запущен на другом компьютере в локальной сети, используйте dev-прокси React к backend и относительные запросы `/api/v1/…`. Укажите адрес удалённого API только в настройке прокси, а browser origin React добавьте в `AUTH_ALLOWED_ORIGINS` на backend. Сервер backend должен слушать доступный интерфейс этой сети. Основной сценарий для Ксюши — запуск обоих приложений на её компьютере.
