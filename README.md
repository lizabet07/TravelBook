# TravelBook

TravelBook — личный помощник путешественника, который команда разрабатывает в рамках университетского проекта.

## Команда

| Участница | Зона ответственности |
| --- | --- |
| Лиза | Backend |
| Ксюша | Frontend |
| Вика | База данных и дополнительная серверная логика |

## Технологии

- Backend: Python, FastAPI и SQLAlchemy.
- Frontend: React и JavaScript.
- База данных: Microsoft SQL Server. Подключение из Python через SQLAlchemy, `pyodbc` и Microsoft ODBC Driver 18 for SQL Server. Миграции управляются Alembic.
- Совместная работа: Git и GitHub.

## Возможности

- Регистрация, вход, профиль и автоматическое восстановление сессии.
- Поиск, создание и редактирование поездок с несколькими городами, датами, статусом, бюджетом и личными фотографиями.
- Каталог стран, городов и достопримечательностей с координатами, изображениями и атрибуцией. Избранное, отзывы и оценки.
- Интерактивные карты на Leaflet с данными OpenStreetMap, календарь и колесо путешествий.
- План по дням, список вещей, фактические расходы и остаток бюджета, статистика посещений и обратный отсчёт.
- Совместные поездки с приглашениями и ролями владельца, редактора и наблюдателя. Участники могут скачать путеводитель в PDF.

## Текущие ограничения

- Администратор модерирует отзывы в интерфейсе. Создание, редактирование и удаление достопримечательностей выполняются через API.
- Карта использует внешние тайлы OpenStreetMap. Полный каталог при первом импорте скачивает проверенные изображения с Wikimedia Commons.
- PDF включает маршрут, даты, бюджет, описание и план по дням. Фактические расходы и список вещей доступны в интерфейсе поездки.
- Для общего доступа к сайту требуется отдельное развёртывание. Инструкция ниже запускает приложение локально.

Маршруты и команды для React описаны в [руководстве фронтенда](docs/FRONTEND_GUIDE.md). Снимок открытых данных хранится в `database/catalog/`.

## Локальный запуск в Windows

Из корня TravelBook выполните в PowerShell:

```powershell
python -m venv backend/.venv
& backend/.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
& backend/.venv/Scripts/python.exe -m uvicorn main:app --app-dir backend --host 127.0.0.1 --port 8000
```

- `http://127.0.0.1:8000/` — приветствие API.
- `http://127.0.0.1:8000/health` — проверка доступности API.
- `http://127.0.0.1:8000/health/db` — проверка базы данных. Доступная база возвращает `200 {"status":"ok"}`, недоступная — `503 {"status":"unavailable"}`.
- `http://127.0.0.1:8000/docs` — интерактивная документация.

Для остановки сервера нажмите Ctrl+C.

После настройки базы и API откройте второе окно PowerShell из корня проекта и запустите React:

```powershell
Set-Location frontend
npm ci
$env:VITE_API_BASE_URL = 'http://127.0.0.1:8000'
npm run dev -- --host 127.0.0.1 --port 5173
```

Откройте `http://127.0.0.1:5173/`. Используйте одинаковое имя хоста для backend и frontend, чтобы браузер отправлял cookie сессии.

## Локальное подключение к базе данных

На машине backend нужен Microsoft ODBC Driver 18 for SQL Server. Python-зависимости устанавливаются из `backend/requirements.txt`. Для подключения используются база `TravelBook` и учётная запись Windows, под которой запущен backend. Эта учётная запись должна иметь доступ к базе.

Скопируйте `.env.example` в `.env` в корне проекта. Замените `YOUR_INSTANCE` на имя локального экземпляра SQL Server. В шаблоне сервер `.%5CYOUR_INSTANCE` означает `.\YOUR_INSTANCE`. Если нужен другой формат адреса, URL можно сформировать в PowerShell:

```powershell
$travelBookOdbc = 'DRIVER={ODBC Driver 18 for SQL Server};SERVER=.\YOUR_INSTANCE;DATABASE=TravelBook;Trusted_Connection=yes;Encrypt=yes;TrustServerCertificate=yes'
'DATABASE_URL=mssql+pyodbc:///?odbc_connect=' + [uri]::EscapeDataString($travelBookOdbc)
```

Поместите выведенную строку в `.env`. Параметр `TrustServerCertificate=yes` предназначен для локальной разработки. `.env` исключён из Git. FastAPI открывает подключение при запросе к `/health/db`, а `/health` проверяет только доступность приложения.

## Развёртывание базы для Ксюши и Вики

1. Установите ODBC Driver 18 for SQL Server и Python-зависимости по инструкции выше.
2. В SQL Server Management Studio подключитесь к своему экземпляру под учётной записью Windows. Создайте отдельную пустую базу `TravelBook`, если её ещё нет. Для развёртывания используйте учётную запись с доступом к базе, схемой по умолчанию `dbo`, разрешением `VIEW DEFINITION` на базу и правами создавать таблицы и записывать данные. Владельцу своей локальной базы эти права доступны.
3. Настройте `.env` по шаблону выше. Имя экземпляра может отличаться на каждом компьютере. Для экземпляра по умолчанию можно указать `SERVER=localhost`, для именованного — `SERVER=.\ИМЯ_ЭКЗЕМПЛЯРА`. При изменении строки используйте команду URL-кодирования выше.
4. Из корня проекта выполните команды по очереди в PowerShell. Если команда завершилась ошибкой, сначала исправьте её.

```powershell
& backend/.venv/Scripts/python.exe -m alembic -c backend/alembic.ini upgrade head
& backend/.venv/Scripts/python.exe backend/seed_data.py
& backend/.venv/Scripts/python.exe -m alembic -c backend/alembic.ini current
& backend/.venv/Scripts/python.exe -m alembic -c backend/alembic.ini check
```

Для первого развёртывания миграция проверяет имя базы, схему `dbo` и отсутствие пользовательских таблиц. После развёртывания ожидается ревизия `0004 (head)`, 17 таблиц проекта и служебная таблица `dbo.alembic_version`. Скрипт начального заполнения добавляет минимальные справочники. Для полного каталога из 249 стран и территорий, 50 городов и 200 достопримечательностей выполните [импорт открытых данных](docs/CATALOG_IMPORT.md). После запуска FastAPI маршрут `/health/db` должен вернуть HTTP 200.

## Авторизация

Вика применяет `alembic upgrade head` к своей базе TravelBook. Ревизия `0002` добавляет `auth_sessions` и сохраняет существующую схему и данные. Для локальной работы добавьте в корневой `.env` параметры из `.env.example`. Сгенерируйте отдельный секрет и вставьте его в `AUTH_JWT_SECRET`:

```powershell
& backend/.venv/Scripts/python.exe -c "import secrets; print(secrets.token_hex(32))"
```

Для локального HTTP укажите `AUTH_ENV=local`. Для production используйте `AUTH_ENV=production`, HTTPS и отдельный секрет. Все экземпляры одного окружения должны использовать один ключ. Его замена потребует повторного входа. Укажите точные HTTPS origins frontend и API в `AUTH_ALLOWED_ORIGINS`, через запятую, без путей и завершающих слешей. Разместите frontend и API на одном сайте или проксируйте API через frontend.

Для приглашений установите `TRIP_INVITE_FRONTEND_URL` в публичный origin React. В локальном режиме по умолчанию используется `http://127.0.0.1:5173`. В production нужен явно настроенный HTTPS-origin. Ссылка ведёт на `/invite` во frontend, а формат приглашения и правила обработки описаны в [руководстве](docs/FRONTEND_GUIDE.md#совместные-путешествия).

Приложение ограничивает вход десятью попытками за минутное окно на IP в каждом процессе. Для production с несколькими процессами или репликами настройте общий лимит на входном шлюзе и принимайте заголовки адреса клиента только от доверенного прокси. Развёртывание шлюза не входит в этот проектный этап.

Запуск на другом компьютере, список доступных маршрутов и примеры React описаны в [руководстве для frontend](docs/FRONTEND_GUIDE.md). Refresh-cookie браузер обрабатывает сам. Access JWT хранится в памяти и передаётся как Bearer.

### Проверка в Swagger

Откройте `http://127.0.0.1:8000/docs` и в разделе **Authentication** выполните регистрацию. В `login`, `refresh` и `logout` передайте `x-csrf-protection` со значением `1`. При входе Swagger получает access JWT, а браузер сохраняет refresh-cookie. Вставьте JWT в **Authorize**, вызовите `GET /api/v1/users/me`, обновите токен через `refresh` и замените JWT в **Authorize**. После `logout` запрос с этим JWT должен вернуть `401`.

### Автоматические тесты

```powershell
& backend/.venv/Scripts/python.exe -m pip install -r backend/requirements-dev.txt
& backend/.venv/Scripts/python.exe -m pytest -q backend/tests
$env:TRAVELBOOK_SQL_TESTS = '1'
& backend/.venv/Scripts/python.exe -m pytest -q backend/tests
Remove-Item Env:TRAVELBOOK_SQL_TESTS
```

Первый запуск выполняет проверки без базы. Второй проверяет локальную TravelBook с ревизией `0004`. Большинство сценариев откатывает тестовые записи. Тест параллельных запросов сохраняет временные записи для доступа из двух транзакций и удаляет их в конце. Для него нужен хотя бы один город из начальных данных.
