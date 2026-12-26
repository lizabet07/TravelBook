# Контракт REST API TravelBook

Прикладные маршруты используют префикс `/api/v1`. В таблицах ниже пути указаны относительно него. Проверочные маршруты `GET /` и `GET /health` остаются в корне. Поля и связи описаны в [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md).

## Форматы и доступ

- Тела запросов и ответов используют JSON, кроме загрузки и скачивания фотографий. Идентификаторы `bigint` передаются строками из цифр, включая идентификаторы внутри массивов. Это сохраняет точность в JavaScript.
- Даты передаются как `YYYY-MM-DD`, время как `HH:mm:ss`, отметки времени как ISO 8601 в UTC. Денежные значения передаются десятичными строками с двумя знаками после точки, например `"1500.00"`.
- Хранилище Microsoft SQL Server сохраняет этот контракт. Backend сериализует `datetime2(3)` как UTC, `bit` как JSON-значения `true` и `false`, а `decimal(12,2)` как денежную строку.
- Списки, обозначенные `Page<T>`, возвращают `{items: T[], total: integer, limit: integer, offset: integer}`. Они принимают `limit` от 1 до 100 (по умолчанию 20) и `offset` от 0 (по умолчанию 0). Порядок по умолчанию — `id` по возрастанию, для избранного — `attraction_id`, для плана — дата, время (пустое в конце) и `id`, для расходов — `spent_on` по убыванию, затем `id` по убыванию.
- Каталог использует `CursorPage<T>`: `{items: T[], limit: integer, next_cursor: string | null}`. Первый запрос — без `cursor`, далее `cursor=next_cursor` предыдущего ответа. `limit` от 1 до 100 (20 по умолчанию); `cursor` — строка с положительным ID SQL bigint. `null` означает конец списка. `offset` и `total` здесь не используются. Порядок стабильный: по уникальному `id` по возрастанию. При изменении фильтров нужно начать с первого запроса.
- `POST` принимает перечисленные поля. Знак `?` означает, что поле можно опустить, а пустое nullable-поле можно передать как `null`. При `PATCH` передаются только изменяемые поля из указанного набора, требуется хотя бы одно поле. Обязательные поля базы допускают только значения своего типа. Успешный `204` возвращается без тела.
- «Все» включает гостей. «Вход» требует `Authorization: Bearer <access_token>` и допускает обе роли аккаунта. «Владелец» означает владельца путешествия или отзыва. «Участник» включает владельца, редактора и наблюдателя. Роль аккаунта `admin` даёт права управления каталогом и модерации отзывов. Доступ к поездкам определяется участием, к личным фотографиям — владением.
- Ошибки имеют форму `{"error":{"code":"validation_error","message":"…","fields":{}}}`. `fields` необязателен. Основные статусы — `401` при отсутствующем или недействительном токене и неверном входе, `403` при недостаточной роли, `404` при отсутствующей записи, чужом личном ресурсе или несовпадении дочерней записи с родителем, `409` при конфликте уникальности, ссылок или текущего состояния, `422` при неверных входных данных.

## Представления ответов

| Тип | Поля |
| --- | --- |
| `User` | `id, email, display_name, role, created_at` |
| `Country` | `id, code, name, description, coordinates, photo` |
| `City` | `id, country_id, name, region, description, coordinates, photo` |
| `Attraction` | `id, city_id, name, description, address, average_rating, review_count, coordinates, photo`. Средняя оценка — число, округлённое до двух знаков, или `null`. |
| `CatalogPhoto` | `id, title, author, credit, license_code, license_url, source_url, verified_at, depiction, content_url`. Поле `photo` равно `null`, если для записи нет фото. `depiction` равно `capital`, `country_place`, `city_attraction` или `null`. |
| `Favorite` | `attraction: Attraction, created_at` |
| `Review` | `id, attraction_id, author: {id, display_name}, rating, comment, created_at, updated_at` |
| `Trip` | `id, access_role, title, description, status, start_date, end_date, budget, currency, city_ids, created_at, updated_at` |
| `Photo` | `id, caption, created_at, content_url`. Относительный `content_url` ведёт на защищённый маршрут скачивания. |
| `PlanItem` | `id, day_date, starts_at, title, notes, attraction_id` |
| `PackingItem` | `id, name, is_ready` |
| `ExpenseCategory` | `id, name` |
| `Expense` | `id, category_id, amount, spent_on, description` |
| `ExpenseSummary` | `currency, budget, total, remaining, by_category: [{category_id, name, total}]`. `remaining` равен бюджету минус расходы, может быть отрицательным и равен `null`, если бюджет не задан. Категории без расходов опускаются. |
| `VisitStats` | `country_count, city_count` — количества уникальных посещённых стран и городов. |
| `Countdown` | `start_date, days_left, timezone`. `start_date` может быть `null`. Для поездки со статусом `planned` и датой старта сегодня или позже `days_left` содержит число календарных дней до старта в указанном часовом поясе. В день старта возвращается `0`. Для прошедшей или отсутствующей даты и остальных статусов возвращается `null`. |

## Поиск и фильтрация

- `q` ищет регистронезависимое буквальное вхождение подстроки. У запроса убираются крайние пробелы. После этого допустимо до 120 символов, пустое значение равнозначно отсутствию поиска. Символы `%` и `_` ищутся буквально.
- `GET /trips` ищет среди путешествий текущего пользователя. Достаточно совпадения с `title`, названием одного из городов путешествия или названием его страны. Для `country_id` и `city_id` нужен хотя бы один город путешествия, соответствующий всем переданным географическим фильтрам. Совпадение по названию города или страны ищется среди этих же городов.
- `GET /countries` ищет по названию и описанию; `GET /cities` — по названию, описанию и названию страны.
- `GET /attractions` по умолчанию ищет только по названию достопримечательности. При `search_details=true` дополнительно проверяет описание, адрес и названия города и страны. `city_id` соответствует её городу, `country_id` — стране этого города.
- Все переданные фильтры применяются совместно. При допустимых по формату идентификаторах без совпадений возвращается `200` с пустым списком. Для списков `Page<T>` в `total` учитываются уникальные записи после фильтрации и до пагинации. Сортировка остаётся по `id`.

## Лиза — учётные записи, путешествия, фотографии и каталог достопримечательностей

Проверочные маршруты в корне доступны всем. `GET /` без входных данных возвращает `200 {"message":"TravelBook API"}`. `GET /health` без входных данных возвращает `200 {"status":"ok"}`.

| Метод и путь | Вход | Успех | Доступ |
| --- | --- | --- | --- |
| `POST /auth/register` | `email, password, display_name`. Пароль 8–128 символов. Email приводится к нижнему регистру. `role` запрещено. | `201 User` с ролью `user`, `409` при занятом email | Все |
| `POST /auth/login` | `email, password` и `X-CSRF-Protection: 1` | `200 {access_token, token_type: "bearer", expires_in}` и refresh-cookie. При превышении лимита `429` с `Retry-After` в секундах. | Все |
| `POST /auth/refresh` | Refresh-cookie и `X-CSRF-Protection: 1`, без тела | `200` в формате входа и новая refresh-cookie. Недействительная сессия или повторное предъявление старого токена возвращают `401`. | Действующая сессия с текущим refresh-токеном |
| `POST /auth/logout` | Refresh-cookie при наличии и `X-CSRF-Protection: 1`, без тела | `204`, отзыв распознанной сессии и удаление cookie. Допускается повторный вызов. | Все |
| `GET /users/me` | — | `200 User` | Вход |
| `GET /trips` | Query `q?, status?, country_id?, city_id?, scope?`, пагинация | `200 Page<Trip>`. `scope` принимает `owned` (по умолчанию), `shared` или `all`. | Вход |
| `POST /trips` | `title, status, currency, city_ids` и необязательные `description, start_date, end_date, budget`. Массив городов непустой, без повторов. | `201 Trip` и `ETag` | Вход |
| `GET /trips/{trip_id}` | ID путешествия | `200 Trip` и `ETag` | Участник |
| `GET /trips/{trip_id}/export/pdf` | ID путешествия | `200 application/pdf`, скачивание файла `travelbook-trip-{trip_id}.pdf` | Участник |
| `PATCH /trips/{trip_id}` | ID и поля создания. Переданный `city_ids` заменяет весь список. При наличии участников обязателен актуальный `If-Match` со значением `ETag`. | `200 Trip` и новый `ETag`, `428` без обязательной версии, `412` с устаревшей версией | Владелец или редактор |
| `DELETE /trips/{trip_id}` | ID путешествия | `204` | Владелец |
| `GET /trips/{trip_id}/photos` | ID путешествия, пагинация | `200 Page<Photo>` | Владелец |
| `POST /trips/{trip_id}/photos` | `multipart/form-data`: `file` JPEG, PNG или WebP до 10 МиБ, `caption?` | `201 Photo`; ошибки `413` по размеру, `415` по формату | Владелец |
| `GET /trips/{trip_id}/photos/{photo_id}/content` | ID путешествия и фото | `200`, байты файла с соответствующим `Content-Type` | Владелец |
| `DELETE /trips/{trip_id}/photos/{photo_id}` | ID путешествия и фото | `204` | Владелец |

### Совместные путешествия

| Метод и путь | Вход | Успех | Доступ |
| --- | --- | --- | --- |
| `POST /trips/{trip_id}/invitations` | `role?` (`viewer` по умолчанию), `recipient_user_id?`. Для `editor` получатель обязателен. | `201 Invitation` с полем `invite_url` | Владелец |
| `GET /trips/{trip_id}/invitations` | Пагинация | `200 Page<Invitation>` | Владелец |
| `DELETE /trips/{trip_id}/invitations/{invitation_id}` | ID поездки и приглашения | `204`, отзыв. Для уже принятого приглашения `409`. | Владелец |
| `POST /trip-invitations/accept` | JSON `{token}` | `200 {trip_id, access_role}` | Вход |
| `GET /trips/{trip_id}/members` | Пагинация | `200 Page<TripMember>`. Первым идёт владелец, затем участники по ID. | Участник |
| `PATCH /trips/{trip_id}/members/{user_id}` | `{role}` из `editor, viewer` | `200 TripMember` | Владелец |
| `DELETE /trips/{trip_id}/members/{user_id}` | ID поездки и участника | `204` | Владелец |
| `DELETE /trips/{trip_id}/members/me` | ID поездки | `204` | Редактор или наблюдатель |

`Invitation` содержит `id, trip_id, role, recipient_user_id, created_at, expires_at, status`. Статус принимает `active`, `expired`, `revoked` или `accepted`. Ссылка возвращается только при создании. `TripMember` содержит `user_id, name, role, joined_at`. Email участников отсутствует в ответе.

- Приглашение действует 24 часа и принимается один раз. Повторный запрос с действующим погашенным приглашением от того же участника возвращает его текущую роль. Если участник потерял доступ, использованное приглашение даёт `404`. Ссылка для уже добавленного участника может быть погашена, сохраняя текущую роль.
- Неверные, просроченные, отозванные, чужие адресные и уже использованные другим пользователем ссылки возвращают одинаковый `404`. Создание ограничено 25 ссылками на поездку за 24 часа. Приём ограничен 20 попытками за минутное окно на аккаунт в процессе API. Превышение даёт `429`.
- Посторонний получает `404` для закрытой поездки. Участник без права на действие получает `403`. Владелец может выйти только в рамках будущей передачи владения. Текущие роли читаются из БД.
- При удалении участника отзываются его непогашенные активные приглашения и непогашенные активные ссылки без получателя в этой поездке. Самостоятельный выход прекращает членство, а принятая ссылка остаётся погашенной.
- Для совместимости владелец личной поездки без участников может отправить PATCH без `If-Match`. Если заголовок прислан, версия проверяется и для личной поездки.

### Сессии и интеграция frontend

- Access JWT действует до 15 минут. В каждом защищённом запросе проверяются подпись, срок, активная сессия и текущая роль пользователя из базы.
- Refresh JWT хранится в cookie с `HttpOnly`, `SameSite=Strict` и путём `/api/v1/auth`. В production добавляется `Secure`, cookie называется `__Secure-travelbook_refresh`. При явном локальном режиме HTTP используется `travelbook_refresh`. Сессия действует до семи дней с момента входа. Ротация сохраняет исходный срок.
- Для входа, обновления и выхода frontend посылает `credentials: "include"` и `X-CSRF-Protection: 1`. При наличии `Origin` сервер сверяет его со списком разрешённых источников. Frontend и API должны быть на одном сайте, чтобы браузер отправлял `SameSite=Strict` cookie. Допустимы разные порты, если используется один хост и протокол.
- Access JWT хранится в памяти frontend и отправляется в заголовке `Authorization: Bearer <access_token>`. После перезагрузки страницы запросите новый access JWT через `refresh`. Согласовывайте вызовы `refresh` между вкладками. Повторное предъявление старого подписанного токена отзывает всю сессию, включая ранее выданные access JWT.
- При `401` от `refresh` очистите состояние пользователя и предложите повторный вход. При выходе дождитесь `204` и очистите access JWT. Ошибки авторизации возвращаются в общем формате. Возможные коды включают `invalid_credentials`, `invalid_session`, `csrf_rejected`, `email_in_use`, `forbidden` и `rate_limited`.

### Каталог достопримечательностей

| Метод и путь | Вход | Успех | Доступ |
| --- | --- | --- | --- |
| `GET /attractions` | Query `q?, country_id?, city_id?, search_details?, cursor?, limit?` | `200 CursorPage<Attraction>` | Все |
| `GET /attractions/{attraction_id}` | ID достопримечательности | `200 Attraction` | Все |
| `POST /attractions` | `city_id, name, description?, address?` | `201 Attraction` | Админ |
| `PATCH /attractions/{attraction_id}` | ID и `name?, description?, address?` | `200 Attraction` | Админ |
| `DELETE /attractions/{attraction_id}` | ID достопримечательности | `204` | Админ |
| `PUT /attractions/{attraction_id}/photo` | `multipart/form-data` с `file`, `author`, `source_url`, `license_code`, `credit?` | `200 CatalogPhoto`, создание или атомарная замена фото | Админ |
| `DELETE /attractions/{attraction_id}/photo` | ID достопримечательности | `204`, в том числе при отсутствии фото | Админ |
| `GET /catalog/photos/{photo_id}/content` | ID фотографии каталога | `200`, байты миниатюры JPEG, PNG или WebP | Все |

Для ручной загрузки принимаются JPEG, PNG и WebP до 2 МиБ. Сервер проверяет декодирование и соответствие фактического формата MIME-типу файла. Превышение лимита размера или декодируемых пикселей возвращает `413`, неподдерживаемый тип или повреждённое изображение — `415`. Обязательны имя автора, URL источника с HTTPS без учётных данных и один из кодов лицензии `CC BY 4.0`, `CC BY-SA 4.0`, `CC0 1.0`. URL лицензии определяется сервером. `verified_at` у ручного фото означает дату внесения атрибуции администратором.

При замене фото сохраняется его ID, а версия в `content_url` меняется при изменении байтов. После удаления поле `photo` становится `null`, а запрос байтов удалённого фото возвращает `404`. Импорт Commons сохраняет ручную загрузку и решение администратора оставить достопримечательность без фото.

Город существующей достопримечательности фиксируется при создании. Вложенные маршруты отзывов остаются в зоне Вики.

## Вика — база данных, справочники и дополнительные функции

Вика отвечает за общие модели SQLAlchemy, подключение Microsoft SQL Server, миграции Alembic и начальные данные. Вложенные маршруты проверяют владельца путешествия по тем же правилам, что и основные маршруты Лизы. Структура backend описана в [AGENTS.md](../AGENTS.md).

### Справочники

| Метод и путь | Вход | Успех | Доступ |
| --- | --- | --- | --- |
| `GET /countries` | Query `q?, cursor?, limit?` | `200 CursorPage<Country>` | Все |
| `POST /countries` | `code, name` | `201 Country` | Админ |
| `PATCH /countries/{country_id}` | ID и `code?, name?` | `200 Country` | Админ |
| `DELETE /countries/{country_id}` | ID страны | `204` | Админ |
| `GET /cities` | Query `q?, country_id?, cursor?, limit?` | `200 CursorPage<City>` | Все |
| `POST /cities` | `country_id, name, region?` | `201 City` | Админ |
| `PATCH /cities/{city_id}` | ID и `name?, region?` | `200 City` | Админ |
| `DELETE /cities/{city_id}` | ID города | `204` | Админ |
| `GET /expense-categories` | — | `200 ExpenseCategory[]`, массив по возрастанию `id` без пагинации | Вход |

Страна существующего города фиксируется при создании. Начальные страны, города, достопримечательности и категории расходов доступны через соответствующие маршруты чтения после заполнения базы.

### Избранное и отзывы

| Метод и путь | Вход | Успех | Доступ |
| --- | --- | --- | --- |
| `GET /favorites` | Пагинация | `200 Page<Favorite>`, только свои | Вход |
| `PUT /favorites/{attraction_id}` | ID достопримечательности, без тела | `204`, в том числе при повторном добавлении | Вход |
| `DELETE /favorites/{attraction_id}` | ID достопримечательности, без тела | `204`, в том числе при отсутствии в избранном | Вход |
| `GET /attractions/{attraction_id}/reviews` | ID достопримечательности, пагинация | `200 Page<Review>` | Все |
| `POST /attractions/{attraction_id}/reviews` | ID достопримечательности и `rating, comment?` | `201 Review`; повторный отзыв пользователя возвращает `409` | Вход |
| `PATCH /reviews/{review_id}` | ID и `rating?, comment?` | `200 Review` | Владелец отзыва |
| `DELETE /reviews/{review_id}` | ID отзыва | `204` | Владелец отзыва или админ |

### План, вещи, расходы и статистика

| Метод и путь | Вход | Успех | Доступ |
| --- | --- | --- | --- |
| `GET /trips/{trip_id}/plan-items` | ID путешествия, query `day_date?`, пагинация | `200 Page<PlanItem>` | Участник |
| `POST /trips/{trip_id}/plan-items` | ID путешествия и `day_date, title, starts_at?, notes?, attraction_id?` | `201 PlanItem` | Владелец или редактор |
| `PATCH /trips/{trip_id}/plan-items/{item_id}` | ID путешествия и занятия, поля создания | `200 PlanItem` | Владелец или редактор |
| `DELETE /trips/{trip_id}/plan-items/{item_id}` | ID путешествия и занятия | `204` | Владелец или редактор |
| `GET /trips/{trip_id}/packing-items` | ID путешествия, query `is_ready?`, пагинация | `200 Page<PackingItem>` | Участник |
| `POST /trips/{trip_id}/packing-items` | ID путешествия и `name, is_ready?` (по умолчанию `false`) | `201 PackingItem` | Владелец или редактор |
| `PATCH /trips/{trip_id}/packing-items/{item_id}` | ID путешествия и вещи, `name?, is_ready?` | `200 PackingItem` | Владелец или редактор |
| `DELETE /trips/{trip_id}/packing-items/{item_id}` | ID путешествия и вещи | `204` | Владелец или редактор |
| `GET /trips/{trip_id}/expenses` | ID путешествия, query `category_id?`, пагинация | `200 Page<Expense>`, порядок `spent_on DESC, id DESC` | Участник |
| `POST /trips/{trip_id}/expenses` | ID путешествия и `category_id, amount, spent_on, description?` | `201 Expense` | Владелец или редактор |
| `PATCH /trips/{trip_id}/expenses/{expense_id}` | ID путешествия и расхода, поля создания | `200 Expense` | Владелец или редактор |
| `DELETE /trips/{trip_id}/expenses/{expense_id}` | ID путешествия и расхода | `204` | Владелец или редактор |
| `GET /trips/{trip_id}/expense-summary` | ID путешествия | `200 ExpenseSummary` по всем расходам | Участник |
| `GET /users/me/visit-stats` | — | `200 VisitStats` | Вход |
| `GET /trips/{trip_id}/countdown` | ID путешествия, query `timezone?` в формате IANA, например `Europe/Moscow`, по умолчанию `UTC` | `200 Countdown`. Неизвестный часовой пояс возвращает `422`. | Участник |

Посторонний пользователь, включая администратора без участия в поездке, получает `404`. При попытке записи наблюдатель получает `403`. Статистика посещений учитывает собственные поездки пользователя со статусом `visited`.

## Карты

| Метод и путь | Вход | Успех | Доступ |
| --- | --- | --- | --- |
| `GET /users/me/map` | — | `200 UserMap` | Вход, данные текущего пользователя |
| `GET /trips/{trip_id}/map` | ID путешествия, `limit?`, `offset?` для достопримечательностей | `200 TripMap` | Участник |

| Тип | Поля |
| --- | --- |
| `UserMap` | `countries: MapCountry[], visited_cities: MapCity[]` |
| `TripMap` | `trip_id, status, countries: MapCountry[], cities: MapCity[], attractions: Page<MapAttraction>` |
| `MapCountry` | `id, code, name, statuses: TripStatus[], display_status: TripStatus` |
| `MapCity` | `id, country_id, country_code, name, region, coordinates` |
| `MapAttraction` | `id, city_id, name, address, coordinates` |

- В `UserMap.countries` входят уникальные страны всех поездок пользователя. `statuses` содержит все уникальные статусы поездок в эту страну в порядке `visited`, `planned`, `wishlist`. `display_status` равен первому из них. `visited_cities` содержит уникальные города только из поездок со статусом `visited`. Пустые списки возвращаются с `200`.
- `TripMap` содержит города и страны конкретной доступной поездки. Для каждой страны возвращается статус этой поездки. Каталог на карте включает достопримечательности из её городов. Пагинация применяется к `attractions`, включая записи без координат. Страны, города и достопримечательности упорядочены по ID внутри своих списков. Недоступная или отсутствующая поездка возвращает `404`.
- `coordinates` — `{latitude: number, longitude: number}` в WGS 84 или `null`, если точка недоступна. Координаты хранятся в SQL Server. Геометрия границ стран подключается как отдельный слой по двухбуквенному ISO-коду `code`.

## Покрытие требований

| Функция | Маршруты |
| --- | --- |
| Пользователи, роли и сессии | `/auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout`, `/users/me`, правила доступа к каталогу и модерации |
| Страны и города | `/countries`, `/cities` и маршруты изменения справочников |
| Путешествия, даты, бюджет, описание, статусы и поиск | `/trips`, `/trips/{trip_id}` |
| Фотографии | Вложенные маршруты `/photos`, включая скачивание |
| Каталог, поиск и географические фильтры | `/attractions`, `/attractions/{attraction_id}` |
| Избранное | `/favorites`, `/favorites/{attraction_id}` |
| Оценки и отзывы | `/attractions/{attraction_id}/reviews`, `/reviews/{review_id}` |
| План по дням | Вложенные `/plan-items` с фильтром `day_date` |
| Список вещей и готовность | Вложенные `/packing-items` с полем `is_ready` |
| Расходы по категориям | `/expense-categories`, вложенные `/expenses` и `/expense-summary` |
| Статистика посещений | `/users/me/visit-stats` |
| Карта посещений и метки поездки | `/users/me/map`, `/trips/{trip_id}/map` |
| Совместные путешествия | Вложенные маршруты `/invitations` и `/members`, а также `/trip-invitations/accept` |
| Обратный отсчёт | Вложенный `/countdown` |
