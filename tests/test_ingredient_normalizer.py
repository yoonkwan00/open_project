
import pytest

from app.services.ingredient_normalizer import (
    normalize_ingredient,
    extract_ingredients
)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("계란 2개", "egg"),
        ("달걀 100g", "egg"),
        ("양파 50g", "onion"),
        ("부침두부 100g", "tofu"),
        ("다진 마늘 5g", "garlic"),
        ("고구마 100g", "sweet_potato"),
        ("배추김치 100g", "kimchi"),
        ("닭가슴살 200g", "chicken"),
        ("방울토마토 5개", "tomato"),
        ("사과식초 10g", None),
        ("소금 2g", None),
        ("고춧가루 5g", None),
        ("", None)
    ]
)
def test_normalize_ingredient(text, expected):

    assert normalize_ingredient(text) == expected


def test_multiple_ingredients():

    result = extract_ingredients(
        "계란 2개, 양파 50g, 두부 100g"
    )

    assert result["matched"] == [
        "egg",
        "onion",
        "tofu"
    ]


def test_duplicate_ingredients():

    result = extract_ingredients(
        "달걀 1개, 계란 2개"
    )

    assert result["matched"] == ["egg"]


def test_unmatched_ingredients():

    result = extract_ingredients(
        "계란 2개, 소금 2g, 후추 1g, 새우 20g"
    )

    assert result["matched"] == ["egg"]

    assert result["unmatched"] == ["새우 20g"]

    assert result["seasonings"] == [
        "소금 2g",
        "후추 1g"
    ]


def test_empty_input():

    assert extract_ingredients("") == {
        "matched": [],
        "unmatched": [],
        "seasonings": [],
        "headings": []
    }


def test_newline_separator():

    result = extract_ingredients(
        "계란 2개\n양파 50g"
    )

    assert result["matched"] == [
        "egg",
        "onion"
    ]


def test_serving_prefix():

    assert normalize_ingredient(
        "[1인분]조선부추 50g"
    ) == "chive"


def test_prepared_ingredient():

    assert normalize_ingredient(
        "다진 대파 5g"
    ) == "green_onion"


def test_recipe_title():

    result = extract_ingredients(
        "새우두부계란찜\n연두부 75g, 달걀 30g",
        "새우 두부 계란찜"
    )

    assert result["matched"] == ["tofu", "egg"]

    assert result["unmatched"] == []

    assert result["headings"] == ["새우두부계란찜"]


def test_section_heading():

    result = extract_ingredients(
        "●양념장 :\n다진 마늘 2g, 참기름 2g"
    )

    assert result["matched"] == ["garlic"]

    assert result["seasonings"] == ["참기름 2g"]


def test_inline_section():

    result = extract_ingredients(
        "·양념장 : 저염간장 3g, 다진 대파 5g"
    )

    assert result["matched"] == ["green_onion"]

    assert result["seasonings"] == ["저염간장 3g"]


def test_unknown_food_preserved():

    result = extract_ingredients(
        "새우 20g, 북어채 25g, 달걀 30g"
    )

    assert result["matched"] == ["egg"]

    assert result["unmatched"] == [
        "새우 20g",
        "북어채 25g"
    ]


def test_seasoning_not_matched_as_food():

    result = extract_ingredients(
        "사과식초 10g, 고춧가루 5g, 사과 50g"
    )

    assert result["matched"] == ["apple"]

    assert result["unmatched"] == ["사과식초 10g"]

    assert result["seasonings"] == ["고춧가루 5g"]


def test_real_chive_recipe():

    result = extract_ingredients(
        "[1인분]조선부추 50g, 날콩가루 7g\n"
        "·양념장 : 저염간장 3g, "
        "다진 대파 5g, 다진 마늘 2g, 참깨 약간"
    )

    assert result["matched"] == [
        "chive",
        "green_onion",
        "garlic"
    ]

    assert result["unmatched"] == ["날콩가루 7g"]

    assert "참깨 약간" in result["seasonings"]
