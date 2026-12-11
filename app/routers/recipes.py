from fastapi import APIRouter, Query

from app.services.recipe import (
    RECIPES,
    recommend_recipes
)


router = APIRouter(
    prefix="/api",
    tags=["레시피 추천"]
)


# 전체 레시피 목록 조회
@router.get("/recipes")
def get_recipes():

    return {
        "count": len(RECIPES),
        "recipes": RECIPES
    }


# 냉장고 재료 기반 레시피 추천
@router.get("/recipes/recommend")
def get_recommended_recipes(
    limit: int = Query(
        default=5,
        ge=1,
        le=20,
        description="추천 레시피 개수"
    )
):

    recipes = recommend_recipes(limit)

    return {
        "count": len(recipes),
        "recipes": recipes
    }