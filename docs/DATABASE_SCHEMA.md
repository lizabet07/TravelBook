# Схема базы данных TravelBook

Схема Microsoft SQL Server хранит личные и совместные путешествия и общий каталог. У путешествия один владелец, один или несколько городов назначения и одна валюта. Избранное и отзывы относятся к достопримечательностям. Фотографии принадлежат путешествиям. Контракт доступа и форматы запросов описаны в [API_CONTRACT.md](API_CONTRACT.md).

Ревизия `0002` добавляет `auth_sessions`, ревизия `0003` — `catalog_photos`, ревизия `0004` — `trip_members` и `trip_invitations`. Ревизия `0005` добавляет поддержку ручных фотографий достопримечательностей. Ревизия `0006` обновляет проверки email и роли, запрещает пустые названия поездок, пунктов плана и вещей и добавляет SQL-процедуру регистрации. Всего 17 таблиц проекта. Служебная таблица Alembic учитывается отдельно.

## Условные обозначения

- Все столбцы обязательны, кроме явно помеченных `NULL`.
- `ID` означает `bigint IDENTITY(1,1) NOT NULL PRIMARY KEY`. Внешние ключи имеют тип `bigint`.
- `created_at` и `updated_at` имеют тип `datetime2(3)` в UTC с `DEFAULT SYSUTCDATETIME()`. При изменении записи сервис обновляет `updated_at`.
- Строковые ограничения и наборы значений задаются через `CHECK`. Указанные ограничения уникальности задаются через `UNIQUE` или составной первичный ключ.
- Человекочитаемые строки хранятся в `nvarchar`. Для проверки точного регистра кодов, ролей и статусов используйте бинарную сортировку `Latin1_General_100_BIN2`. Проверки кодов используют `DATALENGTH(code) = 2` и шаблон `[A-Z][A-Z]`, а для валюты — `DATALENGTH(currency) = 3` и шаблон `[A-Z][A-Z][A-Z]`. Email нормализуется в API, а `CHECK` сравнивает его с `LOWER(email)` под бинарной сортировкой.

## Пользователи и каталог

| Таблица | Поля и ограничения | Связи |
| --- | --- | --- |
| `users` | `id` ID, `email nvarchar(254)` UNIQUE в нижнем регистре, `password_hash varchar(255)`, `display_name nvarchar(80)`, `role varchar(10)` из `user, admin` по умолчанию `user`, `created_at`. | Один пользователь владеет многими путешествиями, добавляет избранное и пишет отзывы. |
| `countries` | `id` ID, `code varchar(2)` UNIQUE из двух заглавных латинских букв, `name nvarchar(120)`. | Одна страна включает много городов. Код соответствует ISO 3166-1 alpha-2. |
| `cities` | `id` ID, `country_id bigint`, `name nvarchar(120)`, `region nvarchar(120)` с `DEFAULT N''`. Уникально сочетание `(country_id, region, name)`. | `country_id → countries.id`, NO ACTION. Регион помогает различать одноимённые города. |
| `attractions` | `id` ID, `city_id bigint`, `name nvarchar(160)`, `description nvarchar(max) NULL`, `address nvarchar(240) NULL`. | `city_id → cities.id`, NO ACTION. У города много достопримечательностей. |
| `favorites` | `user_id bigint`, `attraction_id bigint`, `created_at`. Первичный ключ `(user_id, attraction_id)`. | `user_id → users.id`, CASCADE. `attraction_id → attractions.id`, CASCADE. |
| `reviews` | `id` ID, `user_id bigint`, `attraction_id bigint`, `rating smallint` от 1 до 5, `comment nvarchar(max) NULL`, `created_at`, `updated_at`. Уникально сочетание `(user_id, attraction_id)`. | `user_id → users.id`, CASCADE. `attraction_id → attractions.id`, CASCADE. |

### География и медиа каталога

- `countries`, `cities` и `attractions` хранят `latitude` и `longitude` как `decimal(9,6) NULL` в WGS 84. `CHECK` допускает два `NULL` или пару с широтой от −90 до 90 и долготой от −180 до 180. В `countries` и `cities` также добавлено `description nvarchar(max) NULL`.
- `cities.geoname_id bigint NULL` и `attractions.wikidata_qid varchar(24) NULL` идентифицируют импортированные объекты. Фильтрованные уникальные индексы допускают несколько ручных записей с `NULL`.
- `catalog_photos` хранит один проверенный снимок на объект каталога. У записи `id` ID и ровно одна из ссылок `country_id`, `city_id`, `attraction_id`. Фильтрованные уникальные индексы закрепляют связь 1:1, удаление родителя каскадно удаляет его снимок.
- В `catalog_photos` хранятся название фото, автор, дополнительное указание авторства, код и URL лицензии, исходная страница, дата атрибуции и тип изображения по смыслу. Байты хранятся как `varbinary(max)` до 2 МиБ с MIME и SHA-256. Для Commons поля `commons_page_id`, `original_sha1` и `file_timestamp` заполнены. У ручных фото достопримечательностей все три поля равны `NULL`. Это правило проверяет ограничение таблицы. Личные `trip_photos` хранятся отдельно.
- Поле `attractions.catalog_photo_override` имеет тип `bit`, значение по умолчанию `0`. Ручная загрузка, замена или удаление устанавливают `1`, и импорт пропускает фото этой достопримечательности. Изменение метаданных и байтов входит в одну транзакцию. Импорт и ручные операции согласованы через блокировку каталога.

Команды воспроизводимого наполнения описаны в [CATALOG_IMPORT.md](CATALOG_IMPORT.md).

Пароль хранится только как хеш. Регистрация назначает роль `user`. Учётная запись администратора подготавливается при развёртывании. Средняя оценка и число отзывов вычисляются по `reviews`.

### Сессии авторизации

| Поле `auth_sessions` | Тип и ограничения |
| --- | --- |
| `id` | `uniqueidentifier PRIMARY KEY`, UUID назначается приложением |
| `user_id` | `bigint NOT NULL`, ссылка на `users.id` с `ON DELETE CASCADE` и `ON UPDATE NO ACTION` |
| `refresh_hash` | `binary(32) NOT NULL`, SHA-256 текущего refresh JWT |
| `expires_at` | `datetime2(3) NOT NULL`, UTC, фиксируется при входе |
| `revoked_at` | `datetime2(3) NULL`, UTC |

Индексы по `user_id` и `expires_at` поддерживают поиск сессий пользователя и выборку просроченных сессий. Пароли хешируются Argon2id. Refresh-токен хранится только в виде хеша, access JWT в базе не хранится. Для ротации и отзыва строка сессии читается с `UPDLOCK` в транзакции. Новый каскад `users → auth_sessions` заканчивается в таблице сессий.

## Путешествия и личные данные

| Таблица | Поля и ограничения | Связи |
| --- | --- | --- |
| `trips` | `id` ID, `user_id bigint`, `title nvarchar(160)`, `description nvarchar(max) NULL`, `status varchar(12)` из `wishlist, planned, visited`, `start_date date NULL`, `end_date date NULL`, `budget decimal(12,2) NULL` от 0, `currency varchar(3)` из трёх заглавных латинских букв, `created_at`, `updated_at`. | `user_id → users.id`, CASCADE. |
| `trip_cities` | `trip_id bigint`, `city_id bigint`. Первичный ключ `(trip_id, city_id)`. | `trip_id → trips.id`, CASCADE. `city_id → cities.id`, NO ACTION. Связь многие ко многим. |
| `trip_photos` | `id` ID, `trip_id bigint`, `storage_key nvarchar(450)` UNIQUE, `caption nvarchar(240) NULL`, `created_at`. | `trip_id → trips.id`, CASCADE. Файл лежит в закрытом хранилище, в БД хранится его ключ. |
| `trip_plan_items` | `id` ID, `trip_id bigint`, `day_date date`, `starts_at time(0) NULL`, `title nvarchar(160)`, `notes nvarchar(max) NULL`, `attraction_id bigint NULL`. | `trip_id → trips.id`, CASCADE. `attraction_id → attractions.id`, SET NULL. Каждая запись описывает одно занятие на конкретный день. |
| `packing_items` | `id` ID, `trip_id bigint`, `name nvarchar(120)`, `is_ready bit` с `DEFAULT (0)`. | `trip_id → trips.id`, CASCADE. |
| `expense_categories` | `id` ID, `name nvarchar(80)` UNIQUE. Примеры категорий — транспорт, жильё, питание, развлечения, другое. | Общий справочник категорий. |
| `expenses` | `id` ID, `trip_id bigint`, `category_id bigint`, `amount decimal(12,2)` больше 0, `spent_on date`, `description nvarchar(max) NULL`. | `trip_id → trips.id`, CASCADE. `category_id → expense_categories.id`, NO ACTION. |

### Ограничения путешествий

- `wishlist` означает «Хочу посетить», `planned` — «Запланировано», `visited` — «Посещено». Даты проверяются через `CHECK ((status = 'wishlist' AND start_date IS NULL AND end_date IS NULL) OR (start_date IS NOT NULL AND end_date IS NOT NULL AND end_date >= start_date))`. Явные проверки на `NULL` исключают принятие неполной пары дат из-за результата `UNKNOWN`.
- API проверяет, что у путешествия остаётся хотя бы один город. Создание путешествия и запись его городов выполняются в одной транзакции.
- День занятия должен попадать в диапазон дат путешествия включительно. При ссылке на достопримечательность её город должен входить в путешествие. API проверяет это при изменении плана, дат или городов. Изменения, затрагивающие эти условия, сериализуются чтением строки путешествия с `UPDLOCK` в той же транзакции. Город существующей достопримечательности фиксируется при её создании.
- Время занятия задаётся как местное время на месте проведения. Для валюты API принимает код ISO 4217. Расходы хранятся в валюте путешествия. Пока у путешествия есть расходы, смена валюты отклоняется. Создание расхода и смена валюты используют `UPDLOCK` на той же записи путешествия в транзакции. Расход может предшествовать поездке, например при покупке билета.
- Удаление путешествия каскадно удаляет его записи. Сервис также удаляет файлы фотографий и повторяет очистку при сбое хранилища. При попытке удалить используемую справочную запись с `ON DELETE NO ACTION` API возвращает `409`.

### Совместные путешествия

| Таблица или поле | Хранение и ограничения |
| --- | --- |
| `trips.row_version` | SQL Server `rowversion NOT NULL`. СУБД присваивает версии и существующим строкам при миграции. Версия меняется при любом PATCH, включая замену городов. |
| `trip_members` | `trip_id bigint` → `trips.id`, `user_id bigint` → `users.id`, `role varchar(6)` из `editor, viewer`, `joined_at datetime2(3)` UTC. Первичный ключ `(trip_id, user_id)`, дополнительный индекс `(user_id, trip_id)`. |
| `trip_invitations` | `id` ID, `trip_id bigint`, `created_by bigint`, `recipient_user_id bigint NULL`, `accepted_by bigint NULL`, `role varchar(6)`, уникальный `token_hash binary(32)`, UTC-поля `created_at, expires_at, accepted_at NULL, revoked_at NULL` типа `datetime2(3)`. Индекс `(trip_id, expires_at)`. |

`trips.user_id` остаётся источником роли `owner`. Приглашение редактора требует адресного получателя. Время истечения позже времени создания, а `accepted_at` и `accepted_by` заполняются парой. Принятое приглашение не может быть отозванным. У принявшего адресное приглашение ID совпадает с получателем.

Изменения состава, ролей и общей поездки выполняются после `UPDLOCK` на её строке. При принятии ссылки сервис после блокировки повторно читает приглашение и атомарно погашает его вместе с добавлением участника. Для будущих расходов, маршрутов и списков вещей Вика может использовать `require_trip_access(db, user_id, trip_id, permission, for_update=True)` при изменениях и тот же сервис без блокировки при чтении. Укажите нужное разрешение явно: `read`, `edit` или `owner`. Права на вложенный объект проверяются по его `trip_id` после проверки роли.

Внешние ключи к аккаунтам в новых таблицах используют `NO ACTION`. Будущее удаление аккаунта должно обработать его членство и связанные приглашения до удаления пользователя. Это сохраняет один каскадный путь от владельца через поездку к новым таблицам.

### Каскадные действия SQL Server

Действия в таблицах относятся к `ON DELETE`. Все внешние ключи используют `ON UPDATE NO ACTION`. Идентификаторы постоянны.

| Родительская таблица | Действия при удалении |
| --- | --- |
| `users` | `CASCADE` в `trips`, `favorites`, `reviews`, `auth_sessions`. Через `trips` удаляются дочерние записи путешествий. |
| `trips` | `CASCADE` в `trip_cities`, `trip_photos`, `trip_plan_items`, `packing_items`, `expenses`, `trip_members` и `trip_invitations`. |
| `attractions` | `CASCADE` в `favorites`, `reviews` и `catalog_photos`. `SET NULL` в допускающем `NULL` поле `trip_plan_items.attraction_id`. |
| `countries`, `cities` | `CASCADE` только в `catalog_photos`. Остальные ссылки используют `NO ACTION`. |
| `expense_categories` | `NO ACTION` для всех ссылок. |

У каждого корня удаления есть не более одного каскадного пути к любой дочерней таблице. Например, запись плана достижима отдельно от `users` через `trips` и отдельно от `attractions` через `SET NULL`. Эти два пути начинаются с разных таблиц. SQL Server принял DDL ревизии `0001`. Действия всех внешних ключей сверены с системным каталогом. [Правило SQL Server для ошибки 1785](https://learn.microsoft.com/en-us/sql/relational-databases/errors-events/mssqlserver-1785-database-engine-error)

## Индексы и вычисляемые данные

- Первичные ключи и UNIQUE покрывают поиск по идентификаторам и уникальным сочетаниям. Добавить индексы по внешним ключам, где они ещё отсутствуют. Для запросов по путешествиям пользователя использовать `trips(user_id, status)`, для плана — `trip_plan_items(trip_id, day_date)`, для расходов по категориям — `expenses(trip_id, category_id)`.
- Статистика посещений считает уникальные города путешествий владельца со статусом `visited` и уникальные страны этих городов. Отметка «Посещено» относится ко всем городам такого путешествия.
- Обратный отсчёт равен разнице календарных дат `DATEDIFF(day, today, start_date)` для `planned`. Дата `today` определяется в часовом поясе запроса, по умолчанию UTC. В день старта возвращается 0. Для прошедшей даты старта и других статусов возвращается `null`.
- Итоги расходов, обратный отсчёт и статистика вычисляются по запросу и не требуют собственных таблиц.

## Поиск и географические фильтры

- Поиск путешествий ограничивается `trips.user_id`. Названия берутся из `trips.title`, `cities.name` и `countries.name` по цепочке `trip_cities → cities → countries`. Для совпадения по географии использовать `EXISTS` с условиями по одному городу. Это сохраняет одну строку результата на путешествие и корректный `total` при пагинации.
- Поиск достопримечательностей выполняется по `attractions.name`. Город берётся из `attractions.city_id`, страна — из `cities.country_id`.
- Поиск подстроки выполняется через параметризованный `LIKE ... ESCAPE` с Unicode-параметром и регистронезависимой сортировкой `Cyrillic_General_100_CI_AS`. Экранируются `%`, `_`, `[` и сам символ экранирования. Для географических фильтров использовать существующие ключи и индексы по внешним ключам, в частности по `trip_cities.city_id`, `cities.country_id` и `attractions.city_id`.

## Начальные данные

Вика подготавливает небольшой стартовый набор для пустой базы. Примеры ниже определяют минимальный состав.

| Таблица | Записи |
| --- | --- |
| `countries` | `RU` — Россия, `FR` — Франция |
| `cities` | Москва (`RU`), Париж (`FR`, регион Иль-де-Франс) |
| `attractions` | Московский Кремль → Москва, Эйфелева башня → Париж |
| `expense_categories` | Транспорт, Жильё, Питание, Развлечения, Другое |

Данные добавляются отдельным скриптом `backend/seed_data.py` после применения миграции. Скрипт в одной транзакции обрабатывает страны, города, достопримечательности и независимые категории. Страна определяется по коду, город — по стране, региону и названию, достопримечательность — по городу и названию, категория — по названию. Microsoft SQL Server назначает идентификаторы. Повторный запуск пропускает существующие записи, параллельные запуски сериализуются блокировкой SQL Server.

## Модели и миграции

Для всех 17 таблиц проекта применяются декларативные модели SQLAlchemy с единой `Base.metadata`. Alembic использует эту метаинформацию для генерации черновиков миграций, которые Вика проверяет перед применением. Схема создаётся и изменяется миграциями Alembic. Размещение моделей, сессии и миграций описано в [AGENTS.md](../AGENTS.md).
