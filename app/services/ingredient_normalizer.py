
import json
import re
import unicodedata
from pathlib import Path

from app.services.inventory import CATALOG


ROOT = Path(__file__).resolve().parents[2]

ALIAS_PATH = ROOT / "data" / "ingredient_aliases.json"

ALIASES = json.loads(
    ALIAS_PATH.read_text(encoding="utf-8")
)


# 기본 양념 분류
SEASONINGS = [
    "소금",
    "설탕",
    "후추",
    "간장",
    "저염간장",
    "진간장",
    "국간장",
    "참기름",
    "들기름",
    "식용유",
    "올리브유",
    "고춧가루",
    "고추장",
    "된장",
    "멸치액젓",
    "액젓",
    "매실액",
    "요리당",
    "올리고당",
    "참깨",
    "통깨",
    "깨",
    "식초",
    "물"
]


def normalize_text(text: str) -> str:

    text = unicodedata.normalize("NFKC", text)

    return re.sub(r"\s+", "", text).lower()


ALIAS_MAP = {}

for ingredient_id, names in ALIASES.items():

    if ingredient_id not in CATALOG:
        raise ValueError(
            f"등록되지 않은 식재료 ID: {ingredient_id}"
        )

    for name in names:

        alias = normalize_text(name)

        if alias in ALIAS_MAP:
            if ALIAS_MAP[alias] != ingredient_id:
                raise ValueError(
                    f"중복 식재료 별칭: {name}"
                )

        ALIAS_MAP[alias] = ingredient_id


SORTED_ALIASES = sorted(
    ALIAS_MAP,
    key=len,
    reverse=True
)

SORTED_SEASONINGS = sorted(
    SEASONINGS,
    key=len,
    reverse=True
)


def clean_ingredient(text: str) -> str:
    """재료 앞에 붙은 불필요한 표현 제거."""

    text = text.strip()

    # [1인분], [2인분] 등의 표기 제거
    text = re.sub(
        r"^\[\s*\d+\s*인분\s*\]\s*",
        "",
        text
    )

    # 목록 기호 제거
    text = re.sub(
        r"^[●·•▪■※]+\s*",
        "",
        text
    )

    # 양념장 : 저염간장 3g 형태 처리
    if ":" in text:
        text = text.split(":", 1)[1].strip()

    # 손질 방법 제거
    text = re.sub(
        r"^(잘게\s*다진|곱게\s*다진|다진|채\s*썬|"
        r"얇게\s*썬|잘게\s*썬|썬|손질한|으깬)\s*",
        "",
        text
    )

    return text.strip()


def matches_name(text: str, name: str) -> bool:

    if not text.startswith(name):
        return False

    remainder = text[len(name):]

    if not remainder:
        return True

    return bool(
        re.match(
            r"^(?:[0-9(（¼½¾]|약간|조금|적당량)",
            remainder
        )
    )


def normalize_ingredient(text: str) -> str | None:

    text = normalize_text(
        clean_ingredient(text)
    )

    for alias in SORTED_ALIASES:

        if matches_name(text, alias):
            return ALIAS_MAP[alias]

    return None


def is_seasoning(text: str) -> bool:

    text = normalize_text(
        clean_ingredient(text)
    )

    for seasoning in SORTED_SEASONINGS:

        if matches_name(text, seasoning):
            return True

    return False


def is_heading(
    text: str,
    recipe_name: str = ""
) -> bool:

    text = text.strip()

    if not text:
        return True

    # 요리명과 동일한 제목 제거
    if recipe_name:
        if normalize_text(text) == normalize_text(recipe_name):
            return True

    # 구분 제목 제거
    if text.endswith(":"):
        return True

    heading = normalize_text(
        re.sub(r"^[●·•▪■※]+", "", text)
    )

    if heading in {
        "고명",
        "양념",
        "양념장",
        "소스",
        "주재료",
        "부재료",
        "재료"
    }:
        return True

    return False


def extract_ingredients(
    text: str,
    recipe_name: str = ""
) -> dict:
    """공공 레시피 재료를 분류한다."""

    matched = []
    unmatched = []
    seasonings = []
    headings = []

    parts = re.split(
        r"[,，;\n]+",
        text or ""
    )

    for part in parts:

        part = part.strip()

        if not part:
            continue

        if is_heading(part, recipe_name):

            if part not in headings:
                headings.append(part)

            continue

        cleaned = clean_ingredient(part)

        if not cleaned:
            continue

        ingredient_id = normalize_ingredient(cleaned)

        if ingredient_id:

            if ingredient_id not in matched:
                matched.append(ingredient_id)

        elif is_seasoning(cleaned):

            if cleaned not in seasonings:
                seasonings.append(cleaned)

        else:

            if cleaned not in unmatched:
                unmatched.append(cleaned)

    return {
        "matched": matched,
        "unmatched": unmatched,
        "seasonings": seasonings,
        "headings": headings
    }
