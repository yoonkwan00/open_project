"""CLIP 재료 인식 정확도 평가 스크립트.

samples/clip/<재료id>/ 아래 사진으로 ai.clip_classify.classify_image 의
재료별 top-1 / top-3 정확도를 재고, 가장 많이 헷갈린 쌍을 뽑는다.

- 폴더명 = 정답 재료 id (재료 사전에 없는 id면 경고 후 건너뜀)
- 사진 원본은 읽기만 한다 (수정/저장하지 않음)
- EXIF에 GPS 위치정보가 있는 사진은 경고만 출력한다

실행:
    python -m ai.eval_clip
"""

from __future__ import annotations

import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from PIL import Image

from ai.clip_classify import (
    MODEL_NAME,
    PRETRAINED,
    PROJECT_ROOT,
    classify_image,
    load_ingredients,
)

SAMPLES_DIR: Path = PROJECT_ROOT / "samples" / "clip"
REPORT_PATH: Path = PROJECT_ROOT / "reports" / "clip_accuracy.md"
IMAGE_EXTS: frozenset[str] = frozenset({".jpg", ".jpeg", ".png", ".webp"})
TOP_K: int = 3
GPS_IFD_TAG: int = 0x8825


def warn(msg: str) -> None:
    print(f"경고: {msg}", file=sys.stderr)


@dataclass
class Record:
    """사진 1장에 대한 평가 결과."""

    true_id: str
    path: Path
    pred_ids: list[str]

    @property
    def top1(self) -> bool:
        return bool(self.pred_ids) and self.pred_ids[0] == self.true_id

    @property
    def top3(self) -> bool:
        return self.true_id in self.pred_ids[:TOP_K]


@dataclass
class IngredientStat:
    id: str
    ko: str
    n: int = 0
    top1: int = 0
    top3: int = 0

    @property
    def top1_pct(self) -> float:
        return 100.0 * self.top1 / self.n if self.n else 0.0

    @property
    def top3_pct(self) -> float:
        return 100.0 * self.top3 / self.n if self.n else 0.0


@dataclass
class Summary:
    stats: list[IngredientStat]
    total_n: int
    micro_top1: float  # 사진 전체 기준
    micro_top3: float
    macro_top1: float  # 재료별 정확도의 평균
    macro_top3: float
    confusions: list[tuple[str, str, int]]  # (정답 id, 예측 id, 횟수)
    wrong: list[Record] = field(default_factory=list)
    skipped: list[tuple[Path, str]] = field(default_factory=list)


def has_gps(path: Path) -> bool:
    """사진 EXIF에 GPS 정보가 있는지 확인한다 (읽기 전용)."""
    try:
        with Image.open(path) as img:
            return bool(img.getexif().get_ifd(GPS_IFD_TAG))
    except Exception:  # EXIF를 못 읽는 형식/파일이면 GPS 없음으로 본다
        return False


def collect_samples(root: Path, known_ids: set[str]) -> list[tuple[str, Path]]:
    """(정답 id, 사진 경로) 목록. 모르는 id 폴더와 이미지 아닌 파일은 건너뛴다."""
    if not root.is_dir():
        raise ValueError(f"샘플 폴더를 찾을 수 없습니다: {root}")
    samples: list[tuple[str, Path]] = []
    for folder in sorted(p for p in root.iterdir() if p.is_dir()):
        if folder.name not in known_ids:
            warn(f"재료 사전에 없는 id라 건너뜁니다: {folder.name}")
            continue
        for path in sorted(folder.iterdir()):
            if path.is_file() and path.suffix.lower() in IMAGE_EXTS:
                samples.append((folder.name, path))
    return samples


def evaluate(samples: list[tuple[str, Path]]) -> tuple[list[Record], list[tuple[Path, str]]]:
    """사진마다 classify_image 실행. (결과 목록, 건너뛴 사진 목록)을 돌려준다."""
    records: list[Record] = []
    skipped: list[tuple[Path, str]] = []
    for true_id, path in samples:
        if has_gps(path):
            warn(f"EXIF에 GPS 위치정보가 있습니다 (공개 전 제거 권장): {path}")
        try:
            preds = classify_image(path, top_k=TOP_K)
        except ValueError as e:
            warn(f"사진을 건너뜁니다: {e}")
            skipped.append((path, str(e)))
            continue
        records.append(Record(true_id, path, [p["id"] for p in preds]))
    return records, skipped


def summarize(
    records: list[Record],
    ko_names: dict[str, str],
    skipped: list[tuple[Path, str]] | None = None,
) -> Summary:
    by_id: dict[str, IngredientStat] = {}
    confusion: Counter[tuple[str, str]] = Counter()
    for r in records:
        st = by_id.setdefault(r.true_id, IngredientStat(r.true_id, ko_names.get(r.true_id, r.true_id)))
        st.n += 1
        st.top1 += r.top1
        st.top3 += r.top3
        if not r.top1 and r.pred_ids:
            confusion[(r.true_id, r.pred_ids[0])] += 1

    stats = sorted(by_id.values(), key=lambda s: (-s.top1_pct, s.id))
    total = len(records)
    micro1 = 100.0 * sum(r.top1 for r in records) / total if total else 0.0
    micro3 = 100.0 * sum(r.top3 for r in records) / total if total else 0.0
    macro1 = sum(s.top1_pct for s in stats) / len(stats) if stats else 0.0
    macro3 = sum(s.top3_pct for s in stats) / len(stats) if stats else 0.0
    # 횟수 내림차순, 같으면 id 순으로 고정 (실행마다 순서가 바뀌지 않게)
    confusions = sorted(((t, p, c) for (t, p), c in confusion.items()), key=lambda x: (-x[2], x[0], x[1]))[:5]
    return Summary(
        stats=stats,
        total_n=total,
        micro_top1=micro1,
        micro_top3=micro3,
        macro_top1=macro1,
        macro_top3=macro3,
        confusions=confusions,
        wrong=[r for r in records if not r.top1],
        skipped=list(skipped or []),
    )


def _rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def render_markdown(s: Summary, ko_names: dict[str, str]) -> str:
    def name(i: str) -> str:
        return f"{ko_names.get(i, i)}({i})"

    lines = [
        "# CLIP 재료 인식 정확도",
        "",
        f"- 모델: open_clip `{MODEL_NAME}` / pretrained=`{PRETRAINED}` (제로샷)",
        f"- 평가 사진: {s.total_n}장, 재료 {len(s.stats)}종",
        f"- 생성: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
        "## 재료별 정확도",
        "",
        "| 재료 | 사진 수 | top-1 % | top-3 % |",
        "|---|---:|---:|---:|",
    ]
    for st in s.stats:
        lines.append(f"| {name(st.id)} | {st.n} | {st.top1_pct:.1f} | {st.top3_pct:.1f} |")
    lines += [
        f"| **전체 (사진 기준)** | {s.total_n} | {s.micro_top1:.1f} | {s.micro_top3:.1f} |",
        f"| **재료 평균** | - | {s.macro_top1:.1f} | {s.macro_top3:.1f} |",
        "",
        "## 가장 많이 헷갈린 쌍 (정답 → top-1 예측, 상위 5개)",
        "",
    ]
    if s.confusions:
        lines += [f"{i}. {name(t)} → {name(p)}: {c}회" for i, (t, p, c) in enumerate(s.confusions, 1)]
    else:
        lines.append("없음 (모든 사진 top-1 정답)")
    lines += ["", "## top-1이 틀린 사진", ""]
    if s.wrong:
        lines += ["| 사진 | 정답 | 예측 top-3 |", "|---|---|---|"]
        for r in s.wrong:
            preds = ", ".join(name(p) for p in r.pred_ids)
            lines.append(f"| {_rel(r.path)} | {name(r.true_id)} | {preds} |")
    else:
        lines.append("없음")
    if s.skipped:
        lines += ["", "## 건너뛴 사진", ""]
        lines += [f"- {_rel(p)}: {reason}" for p, reason in s.skipped]
    return "\n".join(lines) + "\n"


def main(samples_dir: Path = SAMPLES_DIR, report_path: Path = REPORT_PATH) -> int:
    ingredients = load_ingredients()
    ko_names = {item["id"]: item["ko"] for item in ingredients}
    try:
        samples = collect_samples(samples_dir, set(ko_names))
    except ValueError as e:
        print(f"오류: {e}", file=sys.stderr)
        return 1
    if not samples:
        print(f"오류: 평가할 사진이 없습니다: {samples_dir}", file=sys.stderr)
        return 1

    records, skipped = evaluate(samples)
    summary = summarize(records, ko_names, skipped)
    report = render_markdown(summary, ko_names)

    print(report)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(report, encoding="utf-8")
    print(f"결과 저장: {_rel(report_path)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
