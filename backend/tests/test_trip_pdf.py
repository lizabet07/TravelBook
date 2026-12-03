from datetime import date, time
from io import BytesIO

from pypdf import PdfReader
from sqlalchemy import insert

from app.models import TripPlanItem
from test_collaboration import accept, account_id, extract_token, invite


def create_trip(client, owner, geography, description):
    return client.post("/api/v1/trips", headers=owner, json={
        "title": "Путеводитель <Москва & Париж>", "status": "planned",
        "currency": "EUR", "budget": "1234.50", "description": description,
        "start_date": "2027-01-03", "end_date": "2027-01-07",
        "city_ids": [geography["moscow"], geography["paris"]],
    }).raise_for_status().json()["id"]


def test_trip_pdf_contains_cyrillic_and_sorted_program(sql_client, geography, sign_in):
    client, conn = sql_client
    owner = sign_in()
    trip_id = create_trip(client, owner, geography, "Зимний маршрут\nВторая строка")
    conn.execute(insert(TripPlanItem), [
        {"trip_id": int(trip_id), "day_date": date(2027, 1, 4), "starts_at": None, "title": "Прогулка"},
        {"trip_id": int(trip_id), "day_date": date(2027, 1, 3), "starts_at": None, "title": "Свободный вечер"},
        {"trip_id": int(trip_id), "day_date": date(2027, 1, 3), "starts_at": time(9, 30), "title": "Посещение музея"},
    ])
    response = client.get(f"/api/v1/trips/{trip_id}/export/pdf", headers=owner)
    assert response.status_code == 200 and response.content.startswith(b"%PDF-")
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["cache-control"] == "private, no-store"
    assert response.headers["content-disposition"] == f'attachment; filename="travelbook-trip-{trip_id}.pdf"'
    text = " ".join(
        word for page in PdfReader(BytesIO(response.content)).pages for word in page.extract_text().split()
    )
    for expected in (
        "Путеводитель <Москва & Париж>", "Северная страна", "Южная страна", "Москва", "Париж",
        "03.01.2027", "07.01.2027", "1 234.50 EUR", "Зимний маршрут", "Вторая строка",
        "Программа по дням", "09:30",
    ):
        assert expected in text
    assert text.index("Посещение музея") < text.index("Свободный вечер") < text.index("Прогулка")


def test_trip_pdf_access_and_pagination(sql_client, geography, sign_in):
    client, _ = sql_client
    owner, viewer, editor, outsider = sign_in(), sign_in(), sign_in(), sign_in(admin=True)
    trip_id = create_trip(client, owner, geography, "\n".join(
        f"Описание маршрута, строка {index}" for index in range(150)
    ))
    trip = f"/api/v1/trips/{trip_id}"
    url = f"{trip}/export/pdf"
    assert client.get(url).status_code == 401
    assert client.get(url, headers=outsider).status_code == 404
    for member, invitation_data in (
        (viewer, {}),
        (editor, {"role": "editor", "recipient_user_id": account_id(client, editor)}),
    ):
        token = extract_token(invite(client, trip, owner, **invitation_data))
        accept(client, member, token).raise_for_status()
        result = client.get(url, headers=member).raise_for_status()
        pages = PdfReader(BytesIO(result.content)).pages
        assert len(pages) > 1
        assert "Описание маршрута, строка 149" in pages[-1].extract_text()
        assert all("Программа по дням" not in page.extract_text() for page in pages)
    assert client.delete(f"{trip}/members/me", headers=viewer).status_code == 204
    assert client.get(url, headers=viewer).status_code == 404
