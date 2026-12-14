
import json
import logging
import os
import threading
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv

from app.services.ingredient_normalizer import (
    extract_ingredients
)


ROOT = Path(__file__).resolve().parents[2]

load_dotenv(ROOT / ".env")

logger = logging.getLogger(__name__)

BASE_URL = "https://openapi.foodsafetykorea.go.kr/api"

SERVICE_ID = "COOKRCP01"

CACHE_PATH = ROOT / "data" / "food_api_cache.json"

PAGE_SIZE = 100

CACHE_LOCK = threading.Lock()


class FoodAPIError(Exception):
    pass


def is_enabled():

    return os.getenv(
        "FOOD_API_ENABLED",
        "false"
    ).lower() == "true"


def fetch_recipes(start: int, end: int):

    api_key = os.getenv("FOOD_API_KEY", "").strip()

    if not api_key:
        raise FoodAPIError("API 인증키가 없습니다.")

    url = (
        f"{BASE_URL}/{api_key}/"
        f"{SERVICE_ID}/json/{start}/{end}"
    )

    try:

        response = httpx.get(
            url,
            timeout=15.0
        )

        response.raise_for_status()

        data = response.json()

    except (httpx.HTTPError, ValueError):

        # 인증키가 포함된 URL 노출 방지
        raise FoodAPIError(
            "공공 레시피 API 요청 실패"
        ) from None

    if not isinstance(data, dict):
        raise FoodAPIError("잘못된 API 응답")

    result = data.get(SERVICE_ID)

    if not isinstance(result, dict):
        raise FoodAPIError("잘못된 API 응답 구조")

    result_info = result.get("RESULT", {})

    code = result_info.get("CODE")

    if code == "INFO-200":
        return []

    if code != "INFO-000":
        raise FoodAPIError(
            "공공 레시피 API 처리 실패"
        )

    rows = result.get("row", [])

    if not isinstance(rows, list):
        raise FoodAPIError("잘못된 레시피 데이터")

    return rows


def convert_recipe(row: dict) -> dict | None:

    recipe_id = str(
        row.get("RCP_SEQ") or ""
    ).strip()

    name = str(
        row.get("RCP_NM") or ""
    ).strip()

    raw_ingredients = str(
        row.get("RCP_PARTS_DTLS") or ""
    ).strip()

    if not recipe_id or not name:
        return None

    normalized = extract_ingredients(
        raw_ingredients,
        name
    )

    if not normalized["matched"]:
        return None

    steps = []

    for index in range(1, 21):

        step = str(
            row.get(f"MANUAL{index:02d}") or ""
        ).strip()

        if step:
            steps.append(step)

    return {
        "id": f"food_{recipe_id}",
        "name": name,

        "ingredients": normalized["matched"],

        "unmatched": normalized["unmatched"],

        "seasonings": normalized["seasonings"],

        "raw_ingredients": raw_ingredients,

        "steps": steps,

        "image": (
            row.get("ATT_FILE_NO_MAIN")
            or row.get("ATT_FILE_NO_MK")
            or ""
        ),

        "category": row.get("RCP_PAT2") or "",

        "method": row.get("RCP_WAY2") or "",

        "time": None,

        "difficulty": None,

        "source": "food_api"
    }


def collect_recipes(max_recipes: int = 300):

    recipes = {}

    for start in range(
        1,
        max_recipes + 1,
        PAGE_SIZE
    ):

        end = min(
            start + PAGE_SIZE - 1,
            max_recipes
        )

        rows = fetch_recipes(start, end)

        if not rows:
            break

        for row in rows:

            if not isinstance(row, dict):
                continue

            recipe = convert_recipe(row)

            if recipe:

                recipes[recipe["id"]] = recipe

        if len(rows) < end - start + 1:
            break

    return list(recipes.values())


def read_cache():

    try:

        data = json.loads(
            CACHE_PATH.read_text(encoding="utf-8")
        )

        if not isinstance(data, dict):
            return None

        if not isinstance(data.get("recipes"), list):
            return None

        if not isinstance(
            data.get("updated_at"),
            (int, float)
        ):
            return None

        return data

    except (OSError, ValueError):

        return None


def write_cache(recipes: list):

    CACHE_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    data = {
        "updated_at": time.time(),
        "count": len(recipes),
        "recipes": recipes
    }

    temporary_path = CACHE_PATH.with_suffix(
        ".json.tmp"
    )

    temporary_path.write_text(
        json.dumps(
            data,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    temporary_path.replace(CACHE_PATH)


def get_public_recipes(force_refresh=False):

    if not is_enabled():
        return []

    with CACHE_LOCK:

        cache = read_cache()

        try:

            cache_hours = max(
                1,
                int(os.getenv(
                    "FOOD_API_CACHE_HOURS",
                    "24"
                ))
            )

            max_recipes = min(
                1000,
                max(
                    1,
                    int(os.getenv(
                        "FOOD_API_MAX_RECIPES",
                        "300"
                    ))
                )
            )

        except ValueError:

            logger.warning("공공 API 환경변수 설정 오류")

            return cache["recipes"] if cache else []

        if cache and not force_refresh:

            age = time.time() - cache["updated_at"]

            if age < cache_hours * 3600:

                return cache["recipes"]

        try:

            recipes = collect_recipes(max_recipes)

            if not recipes:

                return cache["recipes"] if cache else []

            try:

                write_cache(recipes)

            except OSError:

                logger.warning("레시피 캐시 저장 실패")

            return recipes

        except FoodAPIError:

            logger.warning(
                "공공 레시피 API 연결 실패: 캐시 사용"
            )

            return cache["recipes"] if cache else []
