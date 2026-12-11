"""ai.eval_clip 집계 로직 테스트 (classify_image는 가짜로 대체, 모델 로딩 없음)."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

import ai.eval_clip as ev

KO = {"green_onion": "대파", "chive": "쪽파", "onion": "양파", "garlic": "마늘", "egg": "달걀"}

# 파일명 → 가짜 예측 top-3
FAKE_PREDS: dict[str, list[str]] = {
    "go1.jpg": ["green_onion", "chive", "onion"],  # top1 O
    "go2.jpg": ["chive", "green_onion", "onion"],  # top1 X, top3 O  (대파→쪽파)
    "go3.png": ["chive", "onion", "garlic"],  # top1 X, top3 X  (대파→쪽파)
    "on1.jpeg": ["garlic", "onion", "egg"],  # top1 X, top3 O  (양파→마늘)
    "on2.webp": ["onion", "garlic", "egg"],  # top1 O
}


def _fake_classify(image: Any, top_k: int = 3) -> list[dict[str, Any]]:
    name = Path(image).name
    if name == "broken.jpg":
        raise ValueError("이미지 파일이 손상되었거나 읽을 수 없는 형식입니다")
    return [{"id": i, "ko": KO[i], "score": 0.1} for i in FAKE_PREDS[name][:top_k]]


def _make_image(path: Path, gps: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (8, 8), "white")
    fmt = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP"}[path.suffix]
    if gps:
        exif = img.getexif()
        gps_ifd = exif.get_ifd(ev.GPS_IFD_TAG)
        gps_ifd[1] = "N"
        gps_ifd[2] = (37.0, 33.0, 0.0)
        img.save(path, fmt, exif=exif)
    else:
        img.save(path, fmt)


@pytest.fixture
def sample_dir(tmp_path: Path) -> Path:
    root = tmp_path / "samples" / "clip"
    for name in ("go1.jpg", "go2.jpg", "go3.png"):
        _make_image(root / "green_onion" / name)
    _make_image(root / "onion" / "on1.jpeg", gps=True)
    _make_image(root / "onion" / "on2.webp")
    _make_image(root / "unknown_thing" / "x.jpg")  # 사전에 없는 id
    (root / "onion" / "memo.txt").write_text("이미지 아님", encoding="utf-8")
    return root


@pytest.fixture(autouse=True)
def fake_classifier(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ev, "classify_image", _fake_classify)


def test_collect_skips_unknown_id_and_non_images(sample_dir: Path, capsys: pytest.CaptureFixture[str]) -> None:
    samples = ev.collect_samples(sample_dir, set(KO))
    names = sorted(p.name for _, p in samples)
    assert names == ["go1.jpg", "go2.jpg", "go3.png", "on1.jpeg", "on2.webp"]
    assert "unknown_thing" in capsys.readouterr().err


def test_collect_missing_dir_raises(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        ev.collect_samples(tmp_path / "nope", set(KO))


def test_per_ingredient_and_overall_accuracy(sample_dir: Path) -> None:
    records, skipped = ev.evaluate(ev.collect_samples(sample_dir, set(KO)))
    s = ev.summarize(records, KO, skipped)
    by_id = {st.id: st for st in s.stats}

    assert by_id["green_onion"].n == 3
    assert by_id["green_onion"].top1_pct == pytest.approx(100 / 3)
    assert by_id["green_onion"].top3_pct == pytest.approx(200 / 3)
    assert by_id["onion"].n == 2
    assert by_id["onion"].top1_pct == pytest.approx(50.0)
    assert by_id["onion"].top3_pct == pytest.approx(100.0)

    assert s.total_n == 5
    assert s.micro_top1 == pytest.approx(40.0)  # 2/5
    assert s.micro_top3 == pytest.approx(80.0)  # 4/5
    assert s.macro_top1 == pytest.approx((100 / 3 + 50) / 2)
    assert s.macro_top3 == pytest.approx((200 / 3 + 100) / 2)
    assert len(s.wrong) == 3


def test_confusion_pairs_sorted_and_limited() -> None:
    recs = [ev.Record("green_onion", Path(f"g{i}.jpg"), ["chive"]) for i in range(3)]
    recs += [ev.Record("onion", Path(f"o{i}.jpg"), ["garlic"]) for i in range(2)]
    recs += [ev.Record(t, Path(f"{t}.jpg"), [p]) for t, p in [("egg", "onion"), ("garlic", "onion"), ("chive", "egg"), ("egg", "garlic")]]
    recs.append(ev.Record("egg", Path("ok.jpg"), ["egg"]))  # 정답은 혼동에 안 들어감
    s = ev.summarize(recs, KO)
    assert s.confusions[0] == ("green_onion", "chive", 3)
    assert s.confusions[1] == ("onion", "garlic", 2)
    assert len(s.confusions) == 5
    assert all(t != p for t, p, _ in s.confusions)


def test_gps_warning_only_and_originals_untouched(sample_dir: Path, capsys: pytest.CaptureFixture[str]) -> None:
    gps_file = sample_dir / "onion" / "on1.jpeg"
    assert ev.has_gps(gps_file)
    assert not ev.has_gps(sample_dir / "onion" / "on2.webp")

    files = [p for p in sample_dir.rglob("*") if p.is_file()]
    before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    ev.evaluate(ev.collect_samples(sample_dir, set(KO)))
    err = capsys.readouterr().err
    assert "GPS" in err and "on1.jpeg" in err
    assert {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in files} == before


def test_broken_image_is_skipped(tmp_path: Path) -> None:
    broken = tmp_path / "green_onion" / "broken.jpg"
    broken.parent.mkdir(parents=True)
    broken.write_bytes(b"not an image")
    records, skipped = ev.evaluate([("green_onion", broken)])
    assert records == [] and len(skipped) == 1


def test_main_writes_report(sample_dir: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ev, "load_ingredients", lambda: [{"id": k, "ko": v, "en": k, "category": "x"} for k, v in KO.items()])
    report = tmp_path / "out" / "clip_accuracy.md"
    assert ev.main(sample_dir, report) == 0
    text = report.read_text(encoding="utf-8")
    assert "| 대파(green_onion) | 3 | 33.3 | 66.7 |" in text
    assert "| 양파(onion) | 2 | 50.0 | 100.0 |" in text
    assert "**전체 (사진 기준)** | 5 | 40.0 | 80.0 |" in text
    assert "1. 대파(green_onion) → 쪽파(chive): 2회" in text


def test_main_empty_dir_returns_error(tmp_path: Path) -> None:
    (tmp_path / "empty").mkdir()
    assert ev.main(tmp_path / "empty", tmp_path / "r.md") == 1
