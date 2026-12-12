from datetime import date

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from app.services.inventory import (
    CATALOG,
    DAYS,
    register_ingredient,
    list_inventory,
    delete_ingredient,
    update_ingredient
)


# Router 생성
router = APIRouter(
    prefix="/api",
    tags=["재료 관리"]
)


# 재료 등록 요청 데이터 형식
class IngredientCreate(BaseModel):
    ingredient_id: str = Field(
        min_length=1,
        description="재료 ID"
    )

    quantity: float = Field(
        gt=0,
        allow_inf_nan=False,
        description="재료 수량"
    )

    purchased: date | None = Field(
        default=None,
        description="구매일"
    )

    expiry: date | None = Field(
        default=None,
        description="직접 입력한 관리 기한"
    )


# 등록 가능한 전체 재료 조회
@router.get("/ingredients")
def get_ingredients():

    return [
        {
            **item,
            "shelf_life": DAYS[ingredient_id]
        }
        for ingredient_id, item in CATALOG.items()
    ]


# 냉장고 재료 목록 조회
@router.get("/inventory")
def get_inventory():

    return list_inventory()


# 냉장고 재료 등록
@router.post(
    "/inventory",
    status_code=status.HTTP_201_CREATED
)
def create_ingredient(data: IngredientCreate):

    try:
        row_id = register_ingredient(
            ingredient_id=data.ingredient_id,
            quantity=data.quantity,
            purchased=data.purchased,
            expiry=data.expiry
        )

    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=str(e)
        ) from e

    return {
        "message": "재료 등록 성공",
        "id": row_id
    }


# 냉장고 재료 삭제
@router.delete("/inventory/{row_id}")
def remove_ingredient(row_id: int):

    deleted = delete_ingredient(row_id)

    if not deleted:
        raise HTTPException(
            status_code=404,
            detail="등록된 재료를 찾을 수 없습니다."
        )

    return {
        "message": "재료 삭제 성공",
        "id": row_id
    }

class IngredientUpdate(BaseModel):

    quantity: float | None = Field(
        default=None,
        gt=0,
        allow_inf_nan=False,
        description="변경할 재료 수량"
    )

    expiry: date | None = Field(
        default=None,
        description="변경할 관리 기한"
    )


@router.patch("/inventory/{row_id}")
def modify_ingredient(
    row_id: int,
    data: IngredientUpdate
):

    try:

        updated = update_ingredient(
            row_id=row_id,
            quantity=data.quantity,
            expiry=data.expiry
        )

    except ValueError as e:

        raise HTTPException(
            status_code=400,
            detail=str(e)
        ) from e

    if not updated:

        raise HTTPException(
            status_code=404,
            detail="등록된 재료를 찾을 수 없습니다."
        )

    return {
        "message": "재료 수정 성공",
        "id": row_id
    }