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
- База данных: PostgreSQL.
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
- `http://127.0.0.1:8000/docs` — интерактивная документация.

Для остановки сервера нажмите Ctrl+C.
