from decimal import Decimal
from uuid import uuid4


ATTRACTIONS = "/api/v1/attractions"
FAVORITES = "/api/v1/favorites"
REVIEWS = "/api/v1/reviews"


def create_attraction(client, admin, geography):
    response = client.post(
        ATTRACTIONS,
        headers=admin,
        json={
            "city_id": geography["paris"],
            "name": f"Museum-{uuid4().hex}",
            "description": "Test attraction",
            "address": "Test street, 1",
        },
    )

    assert response.status_code == 201

    return response.json()["id"]


# Проверка избранного
def test_favorites(sql_client, geography, sign_in):
    client, _ = sql_client

    admin = sign_in(admin=True)
    user = sign_in()
    other = sign_in()

    attraction_id = create_attraction(
        client, admin, geography
    )

    path = f"{FAVORITES}/{attraction_id}"

    assert client.get(FAVORITES).status_code == 401
    assert client.put(path).status_code == 401

    # Добавление в избранное
    response = client.put(path, headers=user)
    assert response.status_code == 204

    # Получение списка
    result = client.get(
        FAVORITES, headers=user
    ).raise_for_status().json()

    assert result["total"] == 1

    # Повторное добавление
    response = client.put(path, headers=user)
    assert response.status_code == 204

    result = client.get(
        FAVORITES, headers=user
    ).raise_for_status().json()

    assert result["total"] == 1

    # У другого пользователя свой список
    result = client.get(
        FAVORITES, headers=other
    ).raise_for_status().json()

    assert result["total"] == 0

    # Удаление
    response = client.delete(path, headers=user)
    assert response.status_code == 204

    result = client.get(
        FAVORITES, headers=user
    ).raise_for_status().json()

    assert result["total"] == 0


# Проверка создания и изменения отзывов
def test_reviews(sql_client, geography, sign_in):
    client, _ = sql_client

    admin = sign_in(admin=True)
    user = sign_in()

    attraction_id = create_attraction(
        client, admin, geography
    )

    path = f"{ATTRACTIONS}/{attraction_id}/reviews"

    # Создание отзыва
    created = client.post(
        path,
        headers=user,
        json={
            "rating": 5,
            "comment": "Great museum",
        },
    )

    assert created.status_code == 201

    review_id = created.json()["id"]
    review_path = f"{REVIEWS}/{review_id}"

    # Получение отзывов
    result = client.get(
        path
    ).raise_for_status().json()

    assert result["total"] == 1
    assert result["items"][0]["rating"] == 5

    # Редактирование отзыва
    updated = client.patch(
        review_path,
        headers=user,
        json={
            "rating": 4,
            "comment": "Good museum",
        },
    )

    assert updated.status_code == 200
    assert updated.json()["rating"] == 4
    assert updated.json()["comment"] == "Good museum"

    # Удаление отзыва
    deleted = client.delete(
        review_path,
        headers=user,
    )

    assert deleted.status_code == 204

    result = client.get(
        path
    ).raise_for_status().json()

    assert result["total"] == 0


# Проверка некорректных оценок
def test_invalid_reviews(sql_client, geography, sign_in):
    client, _ = sql_client

    admin = sign_in(admin=True)
    user = sign_in()

    attraction_id = create_attraction(
        client, admin, geography
    )

    path = f"{ATTRACTIONS}/{attraction_id}/reviews"

    for rating in [0, 6, -1, 2.5, "5"]:
        response = client.post(
            path,
            headers=user,
            json={"rating": rating},
        )

        assert response.status_code == 422

    result = client.get(
        path
    ).raise_for_status().json()

    assert result["total"] == 0


# Проверка повторного отзыва
def test_duplicate_review(sql_client, geography, sign_in):
    client, _ = sql_client

    admin = sign_in(admin=True)
    user = sign_in()

    attraction_id = create_attraction(
        client, admin, geography
    )

    path = f"{ATTRACTIONS}/{attraction_id}/reviews"

    created = client.post(
        path,
        headers=user,
        json={"rating": 5},
    )

    assert created.status_code == 201

    duplicate = client.post(
        path,
        headers=user,
        json={"rating": 4},
    )

    assert duplicate.status_code == 409

    result = client.get(
        path
    ).raise_for_status().json()

    assert result["total"] == 1


# Проверка средней оценки
def test_average_rating(sql_client, geography, sign_in):
    client, _ = sql_client

    admin = sign_in(admin=True)
    first_user = sign_in()
    second_user = sign_in()

    attraction_id = create_attraction(
        client, admin, geography
    )

    attraction_path = f"{ATTRACTIONS}/{attraction_id}"
    path = f"{attraction_path}/reviews"

    first = client.post(
        path,
        headers=first_user,
        json={"rating": 5},
    )

    assert first.status_code == 201

    second = client.post(
        path,
        headers=second_user,
        json={"rating": 3},
    )

    assert second.status_code == 201

    result = client.get(
        attraction_path
    ).raise_for_status().json()

    assert result["review_count"] == 2
    assert Decimal(str(result["average_rating"])) == Decimal("4")

    # Изменение оценки
    review_id = first.json()["id"]

    updated = client.patch(
        f"{REVIEWS}/{review_id}",
        headers=first_user,
        json={"rating": 4},
    )

    assert updated.status_code == 200

    result = client.get(
        attraction_path
    ).raise_for_status().json()

    assert Decimal(str(result["average_rating"])) == Decimal("3.5")

    # Перерасчёт после удаления
    deleted = client.delete(
        f"{REVIEWS}/{review_id}",
        headers=first_user,
    )

    assert deleted.status_code == 204

    result = client.get(
        attraction_path
    ).raise_for_status().json()

    assert result["review_count"] == 1
    assert Decimal(str(result["average_rating"])) == Decimal("3")

    second_id = second.json()["id"]

    assert client.delete(
        f"{REVIEWS}/{second_id}",
        headers=second_user,
    ).status_code == 204

    result = client.get(
        attraction_path
    ).raise_for_status().json()

    assert result["review_count"] == 0
    assert result["average_rating"] is None


# Проверка прав доступа к отзывам
def test_review_permissions(sql_client, geography, sign_in):
    client, _ = sql_client

    admin = sign_in(admin=True)
    owner = sign_in()
    other = sign_in()

    attraction_id = create_attraction(
        client, admin, geography
    )

    path = f"{ATTRACTIONS}/{attraction_id}/reviews"

    # Без авторизации нельзя оставить отзыв
    assert client.post(
        path,
        json={"rating": 5},
    ).status_code == 401

    created = client.post(
        path,
        headers=owner,
        json={"rating": 5},
    )

    assert created.status_code == 201

    review_id = created.json()["id"]
    review_path = f"{REVIEWS}/{review_id}"

    # Чужой пользователь не может изменить отзыв
    updated = client.patch(
        review_path,
        headers=other,
        json={"rating": 1},
    )

    assert updated.status_code in (403, 404)

    # Чужой пользователь не может удалить отзыв
    deleted = client.delete(
        review_path,
        headers=other,
    )

    assert deleted.status_code in (403, 404)

    # Отзыв остался без изменений
    result = client.get(
        path
    ).raise_for_status().json()

    assert result["total"] == 1
    assert result["items"][0]["rating"] == 5