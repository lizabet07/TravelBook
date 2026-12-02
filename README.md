# TravelBook

TravelBook — университетский проект личного помощника путешественника.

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

На первом этапе работает минимальный API. Папки `frontend/` и `database/` подготовлены для следующих этапов.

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

Для первого развёртывания миграция проверяет имя базы, схему `dbo` и отсутствие пользовательских таблиц. После развёртывания ожидается ревизия `0001 (head)`, 13 таблиц проекта и служебная таблица `dbo.alembic_version`. Скрипт заполнения добавляет 2 страны, 2 города, 2 достопримечательности и 5 категорий расходов. При повторном запуске все счётчики добавленных записей равны нулю. После запуска FastAPI маршрут `/health/db` должен вернуть HTTP 200.
