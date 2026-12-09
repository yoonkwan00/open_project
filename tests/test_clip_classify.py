from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from ai.clip_classify import INGREDIENTS_PATH, classify_image, load_ingredients


def test_ingredients_format() -> None:
    items = load_ingredients()
    assert len(items) >= 30
    for item in items:
        for key in ("id", "ko", "en", "category"):
            assert isinstance(item.get(key), str) and item[key], f"{item} 에 {key} 없음"
    ids = [item["id"] for item in items]
    assert len(ids) == len(set(ids)), "id 중복"


def test_ingredients_include_confusable_pairs() -> None:
    ids = {item["id"] for item in load_ingredients(INGREDIENTS_PATH)}
    assert {"green_onion", "chive", "onion", "garlic"} <= ids


def test_missing_file_raises_value_error(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="찾을 수 없습니다"):
        classify_image(tmp_path / "no_such_image.jpg")


def test_corrupt_file_raises_value_error(tmp_path: Path) -> None:
    bad = tmp_path / "broken.jpg"
    bad.write_bytes(b"this is not an image")
    with pytest.raises(ValueError, match="손상"):
        classify_image(bad)


def test_invalid_top_k_raises_value_error() -> None:
    with pytest.raises(ValueError):
        classify_image(Image.new("RGB", (8, 8)), top_k=0)


@pytest.mark.slow
def test_classify_solid_color_image() -> None:
    img = Image.new("RGB", (224, 224), color=(30, 160, 60))
    results = classify_image(img, top_k=3)

    assert len(results) == 3
    for r in results:
        assert set(r.keys()) == {"id", "ko", "score"}
        assert isinstance(r["id"], str) and isinstance(r["ko"], str)
        assert isinstance(r["score"], float) and 0.0 <= r["score"] <= 1.0
    scores = [r["score"] for r in results]
    assert sum(scores) <= 1.0 + 1e-6
    assert scores == sorted(scores, reverse=True)


@pytest.mark.slow
def test_classify_from_path(tmp_path: Path) -> None:
    path = tmp_path / "white.png"
    Image.new("RGB", (64, 64), color="white").save(path)
    results = classify_image(path, top_k=5)
    assert len(results) == 5
