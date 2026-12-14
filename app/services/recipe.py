import json

from pathlib import Path

from app.services.inventory import (
    CATALOG,
    list_inventory
)

from app.services.food_api import get_public_recipes


ROOT = Path(__file__).resolve().parents[2]


# 레시피 데이터 불러오기
RECIPES = json.loads(
    (ROOT / "data/recipes.json").read_text(
        encoding="utf-8"
    )
)


# 임박 재료 판단 기준
URGENT_DAYS = 3

# 부족한 재료 감점
MISSING_PENALTY = 10

# 모든 재료를 보유했을 때 추가 점수
COMPLETE_BONUS = 20


# 레시피 데이터 유효성 검사
for recipe in RECIPES:

    unknown_ids = (
        set(recipe["ingredients"]) - set(CATALOG)
    )

    if unknown_ids:
        raise ValueError(
            f"잘못된 레시피 재료 ID: {unknown_ids}"
        )


# 재료 이름 조회
def get_ingredient_name(ingredient_id):

    return CATALOG[ingredient_id]["ko"]


# 남은 일수에 따른 가중치 계산
def calculate_weight(remaining):

    if remaining < 0:
        return 0

    if remaining <= URGENT_DAYS:
        return 50 - remaining * 10

    return 10


# 사용 가능한 재료 목록 생성
def get_available_ingredients():

    available = {}

    for item in list_inventory():

        ingredient_id = item["ingredient_id"]
        remaining = item["remaining"]

        # 관리 기한이 경과한 재료 제외
        if remaining < 0:
            continue

        # 동일 재료가 여러 개 등록된 경우
        # 가장 임박한 재료를 기준으로 사용
        if ingredient_id not in available:

            available[ingredient_id] = remaining

        else:

            available[ingredient_id] = min(
                available[ingredient_id],
                remaining
            )

    return available


# 레시피 추천

def recommend_recipes(limit=5):

    available = get_available_ingredients()

    if not available:
        return []

    results = []

    for recipe in get_all_recipes():

        required = list(
            dict.fromkeys(recipe["ingredients"])
        )

        if not required:
            continue

        matched = []
        missing = []
        urgent = []

        unknown = recipe.get("unmatched", [])

        score = 0

        for ingredient_id in required:

            name = get_ingredient_name(
                ingredient_id
            )

            if ingredient_id in available:

                remaining = available[ingredient_id]

                matched.append(name)

                score += calculate_weight(remaining)

                if remaining <= URGENT_DAYS:

                    urgent.append({
                        "id": ingredient_id,
                        "name": name,
                        "remaining": remaining
                    })

            else:

                missing.append(name)

                score -= MISSING_PENALTY

        if not matched:
            continue

        # 관리 대상이 아닌 식재료도
        # 보유 여부를 확인할 수 없으므로 감점
        score -= len(unknown) * MISSING_PENALTY

        can_cook = (
            len(missing) == 0
            and len(unknown) == 0
        )

        if can_cook:

            score += COMPLETE_BONUS

        total_required = (
            len(required) + len(unknown)
        )

        match_rate = round(
            len(matched) / total_required * 100,
            1
        )

        results.append({

            "id": recipe["id"],

            "name": recipe["name"],

            "score": score,

            "matched": matched,

            "missing": missing + unknown,

            "unmatched": unknown,

            "urgent": urgent,

            "match_rate": match_rate,

            "can_cook": can_cook,

            "time": recipe.get("time"),

            "difficulty": recipe.get("difficulty"),

            "seasonings": recipe.get(
                "seasonings", []
            ),

            "steps": recipe.get("steps", []),

            "source": recipe.get(
                "source", "local"
            ),

            "image": recipe.get("image", ""),

            "category": recipe.get("category", ""),

            "method": recipe.get("method", ""),

            "raw_ingredients": recipe.get(
                "raw_ingredients", ""
            )
        })

    results.sort(
        key=lambda item: (
            -item["score"],
            -len(item["urgent"]),
            -item["match_rate"],
            (
                item["time"]
                if item["time"] is not None
                else float("inf")
            ),
            item["id"]
        )
    )

    return results[:limit]


def get_all_recipes():

    local_recipes = [
        {
            **recipe,
            "source": "local",
            "unmatched": [],
            "image": "",
            "raw_ingredients": ""
        }
        for recipe in RECIPES
    ]

    public_recipes = get_public_recipes()

    return local_recipes + public_recipes