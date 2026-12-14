from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.inventory import DAYS


# ==========================================
# 테스트 환경 설정
# ==========================================

@pytest.fixture
def client(tmp_path, monkeypatch):

    # 실제 DB가 아닌 테스트 전용 DB 사용
    test_db = tmp_path / "test_fridge.sqlite3"

    monkeypatch.setenv(
        "FRIDGE_DB",
        str(test_db)
    )

    monkeypatch.setenv(
        "FOOD_API_ENABLED",
        "false"
    )

    # FastAPI lifespan 실행
    with TestClient(app) as test_client:
        yield test_client


# ==========================================
# 테스트용 재료 등록 함수
# ==========================================

def add_ingredient(
    client,
    ingredient_id="egg",
    quantity=1,
    purchased=None,
    expiry=None
):

    payload = {
        "ingredient_id": ingredient_id,
        "quantity": quantity,
        "purchased": purchased,
        "expiry": expiry
    }

    return client.post(
        "/api/inventory",
        json=payload
    )


# ==========================================
# 1. 기본 서버 테스트
# ==========================================

def test_home(client):

    response = client.get("/")

    assert response.status_code == 200

    assert "FRESH KEEP" in response.text


def test_health(client):

    response = client.get("/api/health")

    assert response.status_code == 200

    assert response.json() == {
        "status": "ok"
    }


# ==========================================
# 2. 재료 조회 테스트
# ==========================================

def test_ingredient_catalog(client):

    response = client.get("/api/ingredients")

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 31

    ids = [item["id"] for item in data]

    assert "egg" in ids
    assert "tofu" in ids
    assert "milk" in ids


def test_empty_inventory(client):

    response = client.get("/api/inventory")

    assert response.status_code == 200

    assert response.json() == []


# ==========================================
# 3. 재료 등록 테스트
# ==========================================

def test_register_ingredient(client):

    response = add_ingredient(
        client,
        ingredient_id="egg",
        quantity=3
    )

    assert response.status_code == 201

    data = response.json()

    assert data["message"] == "재료 등록 성공"

    assert "id" in data

    inventory = client.get(
        "/api/inventory"
    ).json()

    assert len(inventory) == 1

    assert inventory[0]["ingredient_id"] == "egg"

    assert inventory[0]["quantity"] == 3


def test_automatic_expiry(client):

    today = date.today()

    response = add_ingredient(
        client,
        ingredient_id="tofu",
        purchased=today.isoformat()
    )

    assert response.status_code == 201

    inventory = client.get(
        "/api/inventory"
    ).json()

    item = inventory[0]

    expected_expiry = today + timedelta(
        days=DAYS["tofu"]
    )

    assert item["expiry"] == (
        expected_expiry.isoformat()
    )

    assert item["manual"] == 0

    assert item["remaining"] == DAYS["tofu"]


def test_manual_expiry(client):

    today = date.today()

    expiry = today + timedelta(days=1)

    response = add_ingredient(
        client,
        ingredient_id="egg",
        purchased=today.isoformat(),
        expiry=expiry.isoformat()
    )

    assert response.status_code == 201

    inventory = client.get(
        "/api/inventory"
    ).json()

    item = inventory[0]

    assert item["expiry"] == expiry.isoformat()

    assert item["manual"] == 1

    assert item["remaining"] == 1


# ==========================================
# 4. 잘못된 입력 테스트
# ==========================================

def test_invalid_ingredient(client):

    response = add_ingredient(
        client,
        ingredient_id="unknown_food"
    )

    assert response.status_code == 400


def test_negative_quantity(client):

    response = add_ingredient(
        client,
        quantity=-1
    )

    assert response.status_code == 422


def test_zero_quantity(client):

    response = add_ingredient(
        client,
        quantity=0
    )

    assert response.status_code == 422


def test_future_purchase(client):

    future = date.today() + timedelta(days=1)

    response = add_ingredient(
        client,
        purchased=future.isoformat()
    )

    assert response.status_code == 400


def test_invalid_expiry(client):

    today = date.today()

    yesterday = today - timedelta(days=1)

    response = add_ingredient(
        client,
        purchased=today.isoformat(),
        expiry=yesterday.isoformat()
    )

    assert response.status_code == 400


# ==========================================
# 5. 재료 삭제 테스트
# ==========================================

def test_delete_ingredient(client):

    response = add_ingredient(
        client,
        ingredient_id="milk"
    )

    assert response.status_code == 201

    row_id = response.json()["id"]

    response = client.delete(
        f"/api/inventory/{row_id}"
    )

    assert response.status_code == 200

    inventory = client.get(
        "/api/inventory"
    ).json()

    assert inventory == []


def test_delete_missing_ingredient(client):

    response = client.delete(
        "/api/inventory/999999"
    )

    assert response.status_code == 404


# ==========================================
# 6. 레시피 추천 테스트
# ==========================================

def test_recipe_list(client):

    response = client.get("/api/recipes")

    assert response.status_code == 200

    data = response.json()

    assert data["count"] == 8

    assert len(data["recipes"]) == 8


def test_empty_recommendation(client):

    response = client.get(
        "/api/recipes/recommend"
    )

    assert response.status_code == 200

    assert response.json() == {
        "count": 0,
        "recipes": []
    }


def test_urgent_recipe_priority(client):

    today = date.today()

    # 두부: 관리 기한 1일 남음
    response = add_ingredient(
        client,
        ingredient_id="tofu",
        expiry=(
            today + timedelta(days=1)
        ).isoformat()
    )

    assert response.status_code == 201

    # 달걀: 관리 기한 7일 남음
    response = add_ingredient(
        client,
        ingredient_id="egg",
        expiry=(
            today + timedelta(days=7)
        ).isoformat()
    )

    assert response.status_code == 201

    # 양파: 관리 기한 5일 남음
    response = add_ingredient(
        client,
        ingredient_id="onion",
        expiry=(
            today + timedelta(days=5)
        ).isoformat()
    )

    assert response.status_code == 201

    response = client.get(
        "/api/recipes/recommend"
    )

    assert response.status_code == 200

    recipes = response.json()["recipes"]

    assert len(recipes) > 0

    first_recipe = recipes[0]

    assert first_recipe["name"] == "두부 달걀 부침"

    assert first_recipe["score"] == 70

    assert first_recipe["can_cook"] is True

    urgent_ids = [
        item["id"]
        for item in first_recipe["urgent"]
    ]

    assert "tofu" in urgent_ids


def test_expired_ingredient_excluded(client):

    today = date.today()

    response = add_ingredient(
        client,
        ingredient_id="milk",
        purchased=(
            today - timedelta(days=5)
        ).isoformat(),
        expiry=(
            today - timedelta(days=1)
        ).isoformat()
    )

    assert response.status_code == 201

    response = client.get(
        "/api/recipes/recommend"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["count"] == 0

    assert data["recipes"] == []


def test_recipe_limit(client):

    for ingredient_id in [
        "egg",
        "tofu",
        "onion"
    ]:

        response = add_ingredient(
            client,
            ingredient_id=ingredient_id
        )

        assert response.status_code == 201

    response = client.get(
        "/api/recipes/recommend?limit=2"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["count"] == 2

    assert len(data["recipes"]) == 2


@pytest.mark.parametrize(
    "limit",
    [0, -1, 100, "abc"]
)
def test_invalid_recipe_limit(client, limit):

    response = client.get(
        f"/api/recipes/recommend?limit={limit}"
    )

    assert response.status_code == 422


# ==========================================
# 7. 프론트엔드 파일 테스트
# ==========================================

def test_css_file(client):

    response = client.get(
        "/static/style.css"
    )

    assert response.status_code == 200

    assert "text/css" in (
        response.headers["content-type"]
    )


def test_javascript_file(client):

    response = client.get(
        "/static/script.js"
    )

    assert response.status_code == 200

    assert "javascript" in (
        response.headers["content-type"]
    )

    assert "registerIngredient" in response.text

# ==========================================
# 8. 재료 수정 테스트
# ==========================================

def test_update_quantity(client):

    response = add_ingredient(
        client,
        ingredient_id="egg",
        quantity=10
    )

    assert response.status_code == 201

    row_id = response.json()["id"]

    before = client.get("/api/inventory").json()[0]

    response = client.patch(
        f"/api/inventory/{row_id}",
        json={"quantity": 7}
    )

    assert response.status_code == 200

    item = client.get("/api/inventory").json()[0]

    assert item["quantity"] == 7
    assert item["expiry"] == before["expiry"]
    assert item["manual"] == before["manual"]


def test_update_expiry(client):

    response = add_ingredient(
        client,
        ingredient_id="egg",
        quantity=3
    )

    assert response.status_code == 201

    row_id = response.json()["id"]

    new_expiry = (
        date.today() + timedelta(days=2)
    ).isoformat()

    response = client.patch(
        f"/api/inventory/{row_id}",
        json={"expiry": new_expiry}
    )

    assert response.status_code == 200

    item = client.get("/api/inventory").json()[0]

    assert item["expiry"] == new_expiry
    assert item["quantity"] == 3
    assert item["manual"] == 1
    assert item["remaining"] == 2


def test_update_both(client):

    response = add_ingredient(
        client,
        ingredient_id="tofu",
        quantity=5
    )

    assert response.status_code == 201

    row_id = response.json()["id"]

    new_expiry = (
        date.today() + timedelta(days=1)
    ).isoformat()

    response = client.patch(
        f"/api/inventory/{row_id}",
        json={
            "quantity": 2,
            "expiry": new_expiry
        }
    )

    assert response.status_code == 200

    item = client.get("/api/inventory").json()[0]

    assert item["quantity"] == 2
    assert item["expiry"] == new_expiry


@pytest.mark.parametrize("quantity", [0, -1])
def test_update_invalid_quantity(client, quantity):

    response = add_ingredient(client)

    assert response.status_code == 201

    row_id = response.json()["id"]

    response = client.patch(
        f"/api/inventory/{row_id}",
        json={"quantity": quantity}
    )

    assert response.status_code == 422


def test_update_missing_ingredient(client):

    response = client.patch(
        "/api/inventory/999999",
        json={"quantity": 3}
    )

    assert response.status_code == 404


def test_update_empty_payload(client):

    response = add_ingredient(client)

    assert response.status_code == 201

    row_id = response.json()["id"]

    response = client.patch(
        f"/api/inventory/{row_id}",
        json={}
    )

    assert response.status_code == 400


def test_update_invalid_expiry(client):

    response = add_ingredient(client)

    assert response.status_code == 201

    row_id = response.json()["id"]

    yesterday = (
        date.today() - timedelta(days=1)
    ).isoformat()

    response = client.patch(
        f"/api/inventory/{row_id}",
        json={"expiry": yesterday}
    )

    assert response.status_code == 400


def test_update_recipe_priority(client):

    today = date.today()

    response = add_ingredient(
        client,
        ingredient_id="tofu",
        expiry=(today + timedelta(days=7)).isoformat()
    )

    assert response.status_code == 201

    row_id = response.json()["id"]

    response = add_ingredient(
        client,
        ingredient_id="egg",
        expiry=(today + timedelta(days=7)).isoformat()
    )

    assert response.status_code == 201

    before = client.get(
        "/api/recipes/recommend"
    ).json()["recipes"]

    before_recipe = next(
        recipe for recipe in before
        if recipe["id"] == "recipe_001"
    )

    response = client.patch(
        f"/api/inventory/{row_id}",
        json={
            "expiry": (
                today + timedelta(days=1)
            ).isoformat()
        }
    )

    assert response.status_code == 200

    after = client.get(
        "/api/recipes/recommend"
    ).json()["recipes"]

    after_recipe = next(
        recipe for recipe in after
        if recipe["id"] == "recipe_001"
    )

    assert after_recipe["score"] > before_recipe["score"]