import json

from pathlib import Path

from app.services.inventory import (
    CATALOG,
    list_inventory
)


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

    # 등록된 사용 가능 재료가 없으면 빈 목록 반환
    if not available:
        return []

    results = []

    for recipe in RECIPES:

        required = list(
            dict.fromkeys(recipe["ingredients"])
        )

        matched = []
        missing = []
        urgent = []

        score = 0

        for ingredient_id in required:

            name = get_ingredient_name(ingredient_id)

            # 보유 재료
            if ingredient_id in available:

                remaining = available[ingredient_id]

                matched.append(name)

                score += calculate_weight(remaining)

                # 임박 재료
                if remaining <= URGENT_DAYS:

                    urgent.append({
                        "id": ingredient_id,
                        "name": name,
                        "remaining": remaining
                    })

            # 부족한 재료
            else:

                missing.append(name)

                score -= MISSING_PENALTY

        # 보유 재료가 하나도 없는 레시피 제외
        if not matched:
            continue

        # 모든 필수 재료 보유 여부
        can_cook = len(missing) == 0

        if can_cook:
            score += COMPLETE_BONUS

        # 재료 일치율 계산
        match_rate = round(
            len(matched) / len(required) * 100,
            1
        )

        results.append({
            "id": recipe["id"],
            "name": recipe["name"],
            "score": score,
            "matched": matched,
            "missing": missing,
            "urgent": urgent,
            "match_rate": match_rate,
            "can_cook": can_cook,
            "time": recipe["time"],
            "difficulty": recipe["difficulty"],
            "seasonings": recipe["seasonings"],
            "steps": recipe["steps"]
        })

    # 추천 점수 기준 내림차순 정렬
    results.sort(
        key=lambda item: (
            -item["score"],
            -len(item["urgent"]),
            -item["match_rate"],
            item["time"],
            item["id"]
        )
    )

    return results[:limit]