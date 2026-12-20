# Подключение React к TravelBook

## Запуск backend на компьютере Ксюши

1. Получите версию проекта с ревизией Alembic `0006`. Откройте корень TravelBook в PowerShell. Установите Python 3.14 и Microsoft ODBC Driver 18 for SQL Server.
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
& backend/.venv/Scripts/python.exe backend/import_catalog.py --apply
& backend/.venv/Scripts/python.exe -m uvicorn main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Для первого импорта полного каталога нужен доступ к Commons, чтобы скачать закреплённые миниатюры. После импорта API отдаёт их из базы. [Подробнее об импорте](CATALOG_IMPORT.md).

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
| `GET /api/v1/trips` | `200 Page<Trip>`, по умолчанию свои | Bearer JWT и параметры списка, включая `scope` |
| `POST /api/v1/trips` | `201 Trip` | Bearer JWT и JSON путешествия |
| `GET /api/v1/trips/{trip_id}` | `200 Trip` и `ETag` | Bearer JWT участника и ID путешествия |
| `PATCH /api/v1/trips/{trip_id}` | `200 Trip` и новый `ETag` | Bearer JWT владельца или редактора, изменяемые поля и `If-Match` для общей поездки |
| `DELETE /api/v1/trips/{trip_id}` | `204`, без тела | Bearer JWT и ID своего путешествия |
| `GET /api/v1/trips/{trip_id}/photos` | `200 Page<Photo>` | Bearer JWT владельца и параметры пагинации |
| `POST /api/v1/trips/{trip_id}/photos` | `201 Photo` | Bearer JWT владельца, `multipart/form-data` с файлом и подписью |
| `GET /api/v1/trips/{trip_id}/photos/{photo_id}/content` | `200`, байты изображения | Bearer JWT владельца, ID поездки и фотографии |
| `DELETE /api/v1/trips/{trip_id}/photos/{photo_id}` | `204`, без тела | Bearer JWT владельца, ID поездки и фотографии |
| `GET /api/v1/attractions` | `200 Page<Attraction>` | Публично, параметры поиска и списка |
| `GET /api/v1/attractions/{attraction_id}` | `200 Attraction` | Публично, ID достопримечательности |
| `POST /api/v1/attractions` | `201 Attraction` | Bearer JWT администратора и JSON достопримечательности |
| `PATCH /api/v1/attractions/{attraction_id}` | `200 Attraction` | Bearer JWT администратора, ID и изменяемые поля |
| `DELETE /api/v1/attractions/{attraction_id}` | `204`, без тела | Bearer JWT администратора и ID |
| `GET /api/v1/countries` | `200 Page<Country>` | Публично, `limit` и `offset` |
| `GET /api/v1/cities` | `200 Page<City>` | Публично, необязательный `country_id`, `limit` и `offset` |
| `GET /api/v1/catalog/photos/{photo_id}/content` | `200`, байты миниатюры | Публично, ID фотографии каталога |
| `PUT /api/v1/attractions/{attraction_id}/photo` | `200 CatalogPhoto`, загрузка или замена | Bearer JWT администратора и `multipart/form-data` |
| `DELETE /api/v1/attractions/{attraction_id}/photo` | `204`, без тела | Bearer JWT администратора |
| `GET /api/v1/users/me/map` | `200 UserMap`, страны по статусам и посещённые города | Bearer JWT |
| `GET /api/v1/trips/{trip_id}/map` | `200 TripMap`, страны, города и каталог поездки | Bearer JWT участника, ID поездки и пагинация достопримечательностей |
| `GET`, `POST /api/v1/trips/{trip_id}/invitations` | `200 Page<Invitation>` или `201 Invitation` со ссылкой | Bearer JWT владельца, для POST роль и получатель при необходимости |
| `DELETE /api/v1/trips/{trip_id}/invitations/{invitation_id}` | `204`, отзыв приглашения | Bearer JWT владельца |
| `POST /api/v1/trip-invitations/accept` | `200 {trip_id, access_role}` | Bearer JWT и `{token}` |
| `GET /api/v1/trips/{trip_id}/members` | `200 Page<TripMember>` | Bearer JWT участника |
| `PATCH`, `DELETE /api/v1/trips/{trip_id}/members/{user_id}` | `200 TripMember` или `204` | Bearer JWT владельца, для PATCH `{role}` |
| `DELETE /api/v1/trips/{trip_id}/members/me` | `204`, выход из поездки | Bearer JWT редактора или наблюдателя |

Документационные маршруты FastAPI также доступны. `GET /docs` открывает Swagger UI, `GET /redoc` — ReDoc, `GET /openapi.json` — описание OpenAPI. `GET /docs/oauth2-redirect` служит внутренней страницей Swagger UI.

## Маршруты ветки интеграции database

Все пути ниже имеют префикс `/api/v1`. Методы, поля и права каждого маршрута указаны в [контракте API](API_CONTRACT.md).

| Функция | Пути и формат |
| --- | --- |
| Категории расходов | `GET /expense-categories` с Bearer JWT возвращает массив `[{id, name}]` по возрастанию ID без пагинации. |
| Избранное | `GET /favorites` возвращает страницу собственных записей. `PUT` и `DELETE` на `/favorites/{attraction_id}` возвращают `204` без тела. CORS разрешает `PUT` для настроенных origins. |
| Оценки и отзывы | Публичный `GET /attractions/{attraction_id}/reviews` возвращает страницу. Для создания используйте `POST` на тот же путь с оценкой от 1 до 5 и необязательным комментарием. Изменение и удаление идут через `/reviews/{review_id}`. |
| План по дням | Под `/trips/{trip_id}` используйте `/plan-items` и `/plan-items/{item_id}`. Список поддерживает фильтр `day_date` и пагинацию. |
| Список вещей | Под `/trips/{trip_id}` используйте `/packing-items` и `/packing-items/{item_id}`. Список поддерживает фильтр `is_ready` и пагинацию. |
| Фактические расходы | Под `/trips/{trip_id}` используйте `/expenses`, `/expenses/{expense_id}` и `/expense-summary`. Список поддерживает пагинацию и фильтр `category_id`. Порядок по убыванию даты расхода, затем ID. Суммы передаются строками, например `"150.00"`. |
| Статистика | `GET /users/me/visit-stats` возвращает `{country_count, city_count}` для собственных посещённых поездок. |
| Обратный отсчёт | `GET /trips/{trip_id}/countdown?timezone=Europe/Moscow` возвращает `{start_date, days_left, timezone}`. Если дата отсутствует, прошла или статус отличается от `planned`, скройте счётчик при `days_left === null`. Значение `0` означает день начала поездки. |

Используйте `access_role` поездки для показа действий. Владелец и редактор могут менять план, вещи и расходы. Наблюдатель читает эти данные, сводку и отсчёт. Сервер возвращает `403` при записи от наблюдателя и `404` пользователю вне поездки.

## Запланированные маршруты

Изменение справочников стран и городов описано в [контракте API](API_CONTRACT.md).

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

## Путешествия

Все операции требуют `Authorization: Bearer <access_token>`. Для создания отправьте на `POST /api/v1/trips`:

```json
{
  "title": "Две столицы",
  "status": "planned",
  "description": "Весенняя поездка",
  "start_date": "2027-04-03",
  "end_date": "2027-04-10",
  "budget": "850.00",
  "currency": "EUR",
  "city_ids": ["1", "2"]
}
```

Пример HTTP 201. Такой же формат возвращают GET и PATCH для отдельной поездки:

```json
{
  "id": "42",
  "access_role": "owner",
  "title": "Две столицы",
  "status": "planned",
  "description": "Весенняя поездка",
  "start_date": "2027-04-03",
  "end_date": "2027-04-10",
  "budget": "850.00",
  "currency": "EUR",
  "city_ids": ["1", "2"],
  "created_at": "2026-12-02T09:00:00Z",
  "updated_at": "2026-12-02T09:00:00Z"
}
```

- Статусы для интерфейса — `wishlist` («Хочу посетить»), `planned` («Запланировано»), `visited` («Посещено»). Для `wishlist` обе даты можно оставить пустыми. Для остальных статусов обе даты обязательны. Дата окончания должна быть не раньше начала.
- Все ID передаются строками. `city_ids` содержит хотя бы один существующий город и уникальные ID. Пока API справочников запланирован, для интеграционных проверок используйте ID из своей локальной базы после заполнения. Бюджет передаётся строкой с двумя знаками после точки, от `"0.00"` до `"9999999999.99"`, или как `null`. Валюта — код ISO 4217 в верхнем регистре.
- PATCH принимает изменяемые поля. Для формы передавайте последний `ETag` в `If-Match`. Заголовок обязателен для общей поездки, а существующий клиент может редактировать личную поездку без участников без этого заголовка. Например, `{"description":null,"city_ids":["2"]}` очищает описание и заменяет весь список городов одним.
- Для списка используйте `GET /api/v1/trips?q=Париж&status=planned&limit=20&offset=0`. Параметры запроса удобнее формировать через `URLSearchParams`. Поиск охватывает название поездки, города и страны. `country_id` и `city_id` применяются совместно. Результаты сортируются по возрастанию ID, а `total` — количество найденных поездок до пагинации. Например, поиск без совпадений возвращает `{"items":[],"total":0,"limit":20,"offset":0}`.
- `401` означает, что требуется вход или обновление сессии. `404` возвращается для отсутствующей или чужой поездки. `422` означает неверные данные. `409` возможен, если изменение дат или городов конфликтует с существующим планом, либо если у путешествия уже есть расходы и меняется валюта.

## Скачивание путеводителя в PDF

Вызовите `GET /api/v1/trips/{trip_id}/export/pdf` через `fetch` с Bearer JWT. Экспорт доступен владельцу, редактору и наблюдателю. Отсутствующая или недоступная поездка возвращает `404`. Успешный ответ содержит PDF, имя файла доступно в `Content-Disposition`.

```javascript
const response = await fetch(`${api}/api/v1/trips/${tripId}/export/pdf`, {
  headers: { Authorization: `Bearer ${accessToken}` },
});
if (!response.ok) throw new Error((await response.json()).error.message);
const url = URL.createObjectURL(await response.blob());
const link = document.createElement("a");
link.href = url;
link.download = `travelbook-trip-${tripId}.pdf`;
link.click();
setTimeout(() => URL.revokeObjectURL(url), 1000);
```

Путеводитель включает города и страны, даты, бюджет, описание и заполненные дни программы. После готовности модулей Вики в документ можно добавить разделы расходов и списка вещей. Для их экспорта потребуется применить правила доступа этих ресурсов.

Backend включает DejaVu Sans и DejaVu Sans Bold 2.37, поэтому PDF с кириллицей воспроизводится на Windows и Linux без установки системных шрифтов. Текст лицензии находится рядом с TTF. Для другого шрифта с разрешённым встраиванием можно задать `PDF_FONT_REGULAR` и `PDF_FONT_BOLD` в backend `.env` и перезапустить сервер. [Лицензия DejaVu Fonts](https://github.com/dejavu-fonts/dejavu-fonts/blob/version_2_37/LICENSE)

## Совместные путешествия

- Для вкладок используйте `GET /api/v1/trips?scope=owned`, `scope=shared` и `scope=all`. Поле `access_role` принимает `owner`, `editor` или `viewer`. Используйте его для отображения действий. Сервер проверяет права при каждом запросе.
- Владелец создаёт приглашение с `{"role":"viewer"}` или с `{"role":"editor","recipient_user_id":"47"}`. Друг может узнать свой ID через `GET /api/v1/users/me`. Ссылка приходит в `invite_url` только один раз. Владелец отправляет её другу. У обычной ссылки роль наблюдателя, её может принять любой вошедший пользователь, получивший ссылку.
- Обработайте `/invite#token=…` в React. Прочитайте токен из фрагмента, храните его в памяти и сразу очистите адрес через `history.replaceState`. Исключите этот экран из аналитики, передающей URL или тело запроса. После входа и явного подтверждения отправьте Bearer JWT и `{"token":"…"}` на `POST /api/v1/trip-invitations/accept`. При перезагрузке страницы пользователь может снова открыть исходную ссылку. Успешный ответ содержит ID поездки и роль.
- Для формы редактирования сначала сделайте GET карточки и прочитайте `response.headers.get("ETag")`. Отправьте это значение без изменений в `If-Match` на PATCH. Сохраните новый `ETag` из ответа. При `412` загрузите свежие данные и дайте пользователю сверить их с черновиком. `428` означает, что PATCH пришёл без версии.
- `GET /members` доступен участникам. Владелец управляет ссылками, ролями и удалением. Редактор и наблюдатель могут выйти через `DELETE /members/me`. `403` означает нехватку прав, `404` — недоступную поездку или недействительную ссылку. Открытая поездка после отзыва доступа может оставаться на экране до следующего запроса. При отказе очистите её данные из локального состояния.
- Личные фотографии доступны владельцу. В ветке интеграции права на общие расходы, план и список вещей определяет роль участника поездки.

## Фотографии путешествий

Фотографии принадлежат владельцу поездки. Для списка используйте `GET /api/v1/trips/{trip_id}/photos?limit=20&offset=0`. Ответ содержит `items`, `total`, `limit` и `offset`. Пример записи:

```json
{
  "id": "17",
  "caption": "Вид на город",
  "created_at": "2026-12-02T09:00:00Z",
  "content_url": "/api/v1/trips/42/photos/17/content"
}
```

Для загрузки передайте один `file` в `FormData` и при необходимости `caption` до 240 символов. Браузер сам выставит `Content-Type` с multipart boundary. Сервер определяет формат по содержимому. Допустимы JPEG, PNG и WebP с размером до 10 МиБ. Сервер также ограничивает общий размер декодированных кадров 40 миллионами пикселей. `413` означает превышение одного из лимитов, `415` — неподдерживаемый или повреждённый файл.

```javascript
const form = new FormData();
form.append("file", file);
if (caption) form.append("caption", caption);
const authorization = { Authorization: `Bearer ${accessToken}` };

const response = await fetch(`${api}/api/v1/trips/${tripId}/photos`, {
  method: "POST",
  headers: authorization,
  body: form,
});
if (!response.ok) throw new Error((await response.json()).error.message);
const photo = await response.json();

const image = await fetch(new URL(photo.content_url, api), {
  headers: authorization,
});
if (!image.ok) throw new Error("Не удалось загрузить фотографию");
const objectUrl = URL.createObjectURL(await image.blob());
// Передайте objectUrl в src. Вызовите URL.revokeObjectURL(objectUrl) при замене фото или размонтировании.
```

`content_url` относительный и защищённый. Передавайте JWT заголовком при запросе байтов. Для удаления используйте `DELETE /api/v1/trips/{trip_id}/photos/{photo_id}`. При удалении поездки все её фотографии также удаляются. Чужая поездка, отсутствующее фото и фото из другой поездки возвращают `404`.

Для локального запуска используется закрытая папка `.travelbook-photos` в корне проекта. При необходимости измените `PHOTO_STORAGE_DIR` в backend `.env` и перезапустите сервер. Папку хранилища держите вне статических ресурсов React и вне Git.

## Каталог достопримечательностей

Для публичного списка используйте `GET /api/v1/attractions?q=музей&country_id=1&city_id=2&limit=20&offset=0`. Параметры необязательны. Поиск выполняется по названию без учёта регистра. Фильтры по городу и стране применяются вместе. Список сортируется по возрастанию ID, `total` — количество найденных записей до пагинации.

Пример одной записи из `items` или ответа `GET /api/v1/attractions/42`:

```json
{
  "id": "42",
  "city_id": "2",
  "name": "Исторический музей",
  "description": "Постоянная выставка",
  "address": "Музейная улица, 1",
  "average_rating": null,
  "review_count": 0,
  "coordinates": null,
  "photo": null
}
```

Для добавления отправьте `POST /api/v1/attractions` с JWT администратора и JSON:

```json
{"city_id":"2","name":"Исторический музей","address":"Музейная улица, 1"}
```

- `city_id` должен указывать на существующий город и передаётся строкой. PATCH принимает `name`, `description` и `address`. Описание и адрес можно очистить через `null`.
- Операции записи возвращают `401` без действующей сессии и `403` для роли `user`. Отсутствующая достопримечательность возвращает `404`, неверные поля — `422`.
- `average_rating` и `review_count` вычисляются по сохранённым оценкам. Маршруты отзывов и избранного доступны в ветке интеграции.
- Для выбора поездок используйте `GET /api/v1/countries` и `GET /api/v1/cities?country_id=2`. После [импорта](CATALOG_IMPORT.md) в каталоге будут 249 стран и территорий, 50 городов и 200 достопримечательностей с координатами и фото.
- Страны, города и достопримечательности возвращают `coordinates` и `photo`. Для фото используйте относительный `photo.content_url` целиком, включая параметр `v`, который меняется при обновлении файла. Рядом покажите `author`, дополнительный `credit` при наличии, лицензию со ссылкой `license_url` и ссылку на исходный файл `source_url`. Метаданные — обычный текст. Для записей без фото используйте заглушку. `address` может отсутствовать.
- В разделе `/admin` администратор выбирает файл, проверяет предварительный просмотр и указывает автора, лицензию и HTTPS-источник. Передавайте `file`, `author`, `license_code`, `source_url` и необязательное `credit` в `FormData`. Браузер выставляет заголовок `Content-Type` вместе с границей multipart. После сохранения используйте фото из ответа. После удаления очищайте его в карточке. Импорт Commons сохраняет оба решения администратора.

## Интерактивные карты

Для карты профиля запросите `/api/v1/users/me/map` с Bearer JWT. Поле `countries` включает все страны пользователя, а `visited_cities` — только города из поездок со статусом `visited`. Пример:

```json
{
  "countries": [
    {"id":"2","code":"FR","name":"Франция","statuses":["visited","planned"],"display_status":"visited"}
  ],
  "visited_cities": [
    {"id":"2","country_id":"2","country_code":"FR","name":"Париж","region":"Иль-де-Франс",
     "coordinates":{"latitude":48.856667,"longitude":2.352222}}
  ]
}
```

Для карты поездки запросите `/api/v1/trips/42/map?limit=20&offset=0`. Ответ содержит `trip_id`, `status`, `countries`, `cities` и `attractions`. Последнее поле — страница `{items,total,limit,offset}`. Города и страны приходят целиком на каждой странице. Пример `attractions.items[0]`:

```json
{
  "id":"7",
  "city_id":"2",
  "name":"Эйфелева башня",
  "address":null,
  "coordinates":{"latitude":48.858297,"longitude":2.294478}
}
```

- Для маркера Leaflet используйте `L.marker([point.coordinates.latitude, point.coordinates.longitude])`. Если `coordinates` равно `null`, показывайте запись в списке: у неё пока нет точки на карте. Для подписей, поступающих из API, задавайте текст через `textContent`.
- Для окрашивания стран загрузите отдельный GeoJSON с разрешённым для проекта использованием и сопоставьте ISO alpha-2 из его свойств с `countries[].code`. В `L.geoJSON` выбирайте стиль по `display_status`. Приоритет — `visited`, затем `planned`, затем `wishlist`. Поле `statuses` позволяет реализовать фильтры по всем статусам. [Руководство Leaflet по GeoJSON](https://leafletjs.com/examples/geojson/)
- Для подложки можно использовать `https://tile.openstreetmap.org/{z}/{x}/{y}.png` при соблюдении политики OSM. Показывайте видимую атрибуцию © OpenStreetMap contributors и соблюдайте ограничения на загрузку и кэширование тайлов. TravelBook выдаёт только данные поездок и координаты. [Правила использования тайлов OpenStreetMap](https://operations.osmfoundation.org/policies/tiles/)
- Координаты привязаны к ID записи в SQL Server. Для записи без точки API возвращает `null`. Справочники карт не обращаются к внешним источникам при запросе.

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
- Для указанных origins разрешены запросы с cookie, методы GET, POST, PATCH и DELETE, заголовки `Authorization`, `Content-Type`, `If-Match` и `X-CSRF-Protection`. Preflight `OPTIONS` обрабатывает middleware. JavaScript может прочитать `ETag` и `Retry-After`. Refresh-cookie обслуживает браузер.
- Если API запущен на другом компьютере в локальной сети, используйте dev-прокси React к backend и относительные запросы `/api/v1/…`. Укажите адрес удалённого API только в настройке прокси, а browser origin React добавьте в `AUTH_ALLOWED_ORIGINS` на backend. Сервер backend должен слушать доступный интерфейс этой сети. Основной сценарий для Ксюши — запуск обоих приложений на её компьютере.
