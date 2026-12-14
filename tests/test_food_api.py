
import time

import httpx
import pytest

from app.services import food_api


@pytest.fixture(autouse=True)
def setup_food_api(tmp_path, monkeypatch):

    monkeypatch.setattr(
        food_api,
        "CACHE_PATH",
        tmp_path / "food_api_cache.json"
    )

    monkeypatch.setenv(
        "FOOD_API_ENABLED", "true"
    )

    monkeypatch.setenv(
        "FOOD_API_KEY", "test_key"
    )

    monkeypatch.setenv(
        "FOOD_API_CACHE_HOURS", "24"
    )


@pytest.fixture
def sample_recipe():

    return {
        "RCP_SEQ": "100",
        "RCP_NM": "두부 계란찜",
        "RCP_PARTS_DTLS": (
            "두부 100g, 계란 2개, "
            "새우 20g, 소금 2g"
        ),
        "RCP_PAT2": "반찬",
        "RCP_WAY2": "찌기",
        "MANUAL01": "재료를 준비한다.",
        "MANUAL02": "재료를 익힌다."
    }


def test_convert_recipe(sample_recipe):

    result = food_api.convert_recipe(
        sample_recipe
    )

    assert result["id"] == "food_100"

    assert result["ingredients"] == [
        "tofu", "egg"
    ]

    assert result["unmatched"] == [
        "새우 20g"
    ]

    assert result["seasonings"] == [
        "소금 2g"
    ]

    assert result["source"] == "food_api"

    assert len(result["steps"]) == 2


def test_invalid_recipe():

    assert food_api.convert_recipe({}) is None


def test_no_supported_ingredients():

    result = food_api.convert_recipe({
        "RCP_SEQ": "200",
        "RCP_NM": "새우 요리",
        "RCP_PARTS_DTLS": "새우 100g"
    })

    assert result is None


def test_fetch_success(monkeypatch, sample_recipe):

    def fake_get(*args, **kwargs):

        return httpx.Response(
            200,
            request=httpx.Request(
                "GET", "https://example.com"
            ),
            json={
                "COOKRCP01": {
                    "RESULT": {
                        "CODE": "INFO-000"
                    },
                    "row": [sample_recipe]
                }
            }
        )

    monkeypatch.setattr(
        food_api.httpx,
        "get",
        fake_get
    )

    assert len(food_api.fetch_recipes(1, 5)) == 1


def test_missing_api_key(monkeypatch):

    monkeypatch.setenv("FOOD_API_KEY", "")

    with pytest.raises(food_api.FoodAPIError):

        food_api.fetch_recipes(1, 5)


def test_write_read_cache(sample_recipe):

    recipe = food_api.convert_recipe(
        sample_recipe
    )

    food_api.write_cache([recipe])

    cache = food_api.read_cache()

    assert cache["count"] == 1

    assert cache["recipes"][0]["id"] == "food_100"


def test_cache_reuse(monkeypatch, sample_recipe):

    recipe = food_api.convert_recipe(
        sample_recipe
    )

    food_api.write_cache([recipe])

    def fail_collect(*args):

        pytest.fail("캐시 사용 중 API 호출 발생")

    monkeypatch.setattr(
        food_api,
        "collect_recipes",
        fail_collect
    )

    assert len(food_api.get_public_recipes()) == 1


def test_api_failure_without_cache(monkeypatch):

    def fail_collect(*args):

        raise food_api.FoodAPIError("연결 실패")

    monkeypatch.setattr(
        food_api,
        "collect_recipes",
        fail_collect
    )

    assert food_api.get_public_recipes() == []


def test_api_failure_with_cache(
    monkeypatch,
    sample_recipe
):

    recipe = food_api.convert_recipe(
        sample_recipe
    )

    food_api.write_cache([recipe])

    def fail_collect(*args):

        raise food_api.FoodAPIError("연결 실패")

    monkeypatch.setattr(
        food_api,
        "collect_recipes",
        fail_collect
    )

    result = food_api.get_public_recipes(
        force_refresh=True
    )

    assert len(result) == 1


def test_disabled_api(monkeypatch):

    monkeypatch.setenv(
        "FOOD_API_ENABLED", "false"
    )

    assert food_api.get_public_recipes() == []


def test_expired_cache(monkeypatch, sample_recipe):

    recipe = food_api.convert_recipe(sample_recipe)

    now = time.time()

    monkeypatch.setattr(
        food_api.time, "time",
        lambda: now - 25 * 3600
    )

    food_api.write_cache([recipe])

    monkeypatch.setattr(
        food_api.time, "time",
        lambda: now
    )

    refreshed = {**recipe, "name": "갱신된 레시피"}

    monkeypatch.setattr(
        food_api,
        "collect_recipes",
        lambda *args: [refreshed]
    )

    result = food_api.get_public_recipes()

    assert result[0]["name"] == "갱신된 레시피"
    assert food_api.read_cache()["updated_at"] == now


from app.services import recipe as recipe_service


def test_public_recipe_recommendation(
    monkeypatch,
    sample_recipe
):

    public_recipe = food_api.convert_recipe(
        sample_recipe
    )

    monkeypatch.setattr(
        recipe_service,
        "get_public_recipes",
        lambda: [public_recipe]
    )

    monkeypatch.setattr(
        recipe_service,
        "get_available_ingredients",
        lambda: {
            "tofu": 1,
            "egg": 2
        }
    )

    results = recipe_service.recommend_recipes(
        limit=20
    )

    result = next(
        item for item in results
        if item["id"] == "food_100"
    )

    assert result["source"] == "food_api"

    assert result["can_cook"] is False

    assert result["unmatched"] == [
        "새우 20g"
    ]

    assert result["match_rate"] == 66.7

    assert result["score"] == 60

    assert result["time"] is None


def test_local_recipe_fallback(monkeypatch):

    monkeypatch.setattr(
        recipe_service,
        "get_public_recipes",
        lambda: []
    )

    monkeypatch.setattr(
        recipe_service,
        "get_available_ingredients",
        lambda: {
            "egg": 1,
            "tofu": 2
        }
    )

    results = recipe_service.recommend_recipes()

    assert len(results) > 0

    assert all(
        item["source"] == "local"
        for item in results
    )


def test_expired_ingredients_not_recommended(
    monkeypatch
):

    monkeypatch.setattr(
        recipe_service,
        "list_inventory",
        lambda: [
            {
                "ingredient_id": "egg",
                "remaining": -1
            }
        ]
    )

    assert (
        recipe_service.get_available_ingredients()
        == {}
    )

    assert recipe_service.recommend_recipes() == []


def test_recipe_source_metadata(
    monkeypatch,
    sample_recipe
):

    public_recipe = food_api.convert_recipe(
        sample_recipe
    )

    monkeypatch.setattr(
        recipe_service,
        "get_public_recipes",
        lambda: [public_recipe]
    )

    recipes = recipe_service.get_all_recipes()

    public = [
        item for item in recipes
        if item["source"] == "food_api"
    ]

    local = [
        item for item in recipes
        if item["source"] == "local"
    ]

    assert len(public) == 1

    assert len(local) == len(
        recipe_service.RECIPES
    )

    assert public[0]["raw_ingredients"]

    assert public[0]["steps"]
