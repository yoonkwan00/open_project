
from fastapi import APIRouter, Query

from app.services.recipe import (
    RECIPES,
    get_all_recipes,
    recommend_recipes
)


router = APIRouter(
    prefix="/api",
    tags=["레시피 추천"]
)


@router.get("/recipes")
def get_recipes():

    recipes = get_all_recipes()

    return {
        "count": len(recipes),

        "local_count": len(RECIPES),

        "public_count": sum(
            recipe.get("source") == "food_api"
            for recipe in recipes
        ),

        "recipes": recipes
    }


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
