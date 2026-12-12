"""OpenCLIP 제로샷 재료 분류 모듈.

사진 1장을 받아 재료 사전(data/ingredients.json)에 있는 재료 중
가장 가능성이 높은 후보 top_k개를 softmax 확률과 함께 돌려준다.

- 모델: open_clip "ViT-B-32", pretrained="openai" (OpenAI 원본 가중치, MIT)
- 활성함수: OpenAI 가중치에 맞춰 QuickGELU 강제 (force_quick_gelu=True)
- device: CPU 고정
- 모델/텍스트 임베딩은 처음 필요할 때 한 번만 계산해 전역 캐시에 둔다.

사용 예:
    python -m ai.clip_classify 사진경로
"""

from __future__ import annotations

import json
import sys
import threading
from pathlib import Path
from typing import Any, Callable

import torch
from PIL import Image, UnidentifiedImageError

MODEL_NAME: str = "ViT-B-32"
PRETRAINED: str = "openai"
DEVICE: str = "cpu"
PROMPT_TEMPLATE: str = "a photo of {en}, a food ingredient"

PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
INGREDIENTS_PATH: Path = PROJECT_ROOT / "data" / "ingredients.json"
REQUIRED_KEYS: tuple[str, ...] = ("id", "ko", "en", "category")

# ---- 전역 캐시 -------------------------------------------------------------
_lock = threading.Lock()
_model: torch.nn.Module | None = None
_preprocess: Callable[[Image.Image], torch.Tensor] | None = None
_tokenizer: Callable[[list[str]], torch.Tensor] | None = None
_ingredients: list[dict[str, str]] | None = None
_text_features: torch.Tensor | None = None


def load_ingredients(path: str | Path = INGREDIENTS_PATH) -> list[dict[str, str]]:
    """재료 사전을 읽고 형식을 검사해 돌려준다.

    Raises:
        ValueError: 파일이 없거나, JSON이 깨졌거나, 형식이 맞지 않을 때.
    """
    path = Path(path)
    try:
        with path.open(encoding="utf-8") as f:
            data: Any = json.load(f)
    except FileNotFoundError as e:
        raise ValueError(f"재료 사전 파일을 찾을 수 없습니다: {path}") from e
    except json.JSONDecodeError as e:
        raise ValueError(f"재료 사전 JSON 형식이 잘못되었습니다: {path} ({e})") from e

    if not isinstance(data, list) or not data:
        raise ValueError(f"재료 사전은 비어 있지 않은 리스트여야 합니다: {path}")

    seen: set[str] = set()
    for i, item in enumerate(data):
        if not isinstance(item, dict):
            raise ValueError(f"재료 사전 {i}번째 항목이 객체가 아닙니다.")
        missing = [k for k in REQUIRED_KEYS if not isinstance(item.get(k), str) or not item[k]]
        if missing:
            raise ValueError(f"재료 사전 {i}번째 항목에 필수 키가 없거나 비어 있습니다: {missing}")
        if item["id"] in seen:
            raise ValueError(f"재료 사전에 중복된 id가 있습니다: {item['id']}")
        seen.add(item["id"])
    return data


def _load_model() -> tuple[torch.nn.Module, Callable[[Image.Image], torch.Tensor]]:
    """모델과 전처리기를 한 번만 로드한다."""
    global _model, _preprocess, _tokenizer
    if _model is None or _preprocess is None:
        with _lock:
            if _model is None or _preprocess is None:
                import open_clip  # 무거운 import는 실제로 필요할 때만

                # OpenAI 원본 가중치는 QuickGELU로 학습됐으므로 강제로 맞춘다.
                # (안 맞추면 경고만 뜨고 임베딩이 미묘하게 틀어져 정확도가 떨어진다)
                model, _, preprocess = open_clip.create_model_and_transforms(
                    MODEL_NAME, pretrained=PRETRAINED, device=DEVICE, force_quick_gelu=True
                )
                model.eval()
                _tokenizer = open_clip.get_tokenizer(MODEL_NAME)
                _preprocess = preprocess
                _model = model
    return _model, _preprocess


def _get_text_features() -> tuple[list[dict[str, str]], torch.Tensor]:
    """재료 사전을 로드하고 프롬프트 텍스트 임베딩을 한 번만 계산한다."""
    global _ingredients, _text_features
    if _ingredients is None or _text_features is None:
        model, _ = _load_model()
        with _lock:
            if _ingredients is None or _text_features is None:
                assert _tokenizer is not None
                ingredients = load_ingredients()
                prompts = [PROMPT_TEMPLATE.format(en=item["en"]) for item in ingredients]
                tokens = _tokenizer(prompts).to(DEVICE)
                with torch.no_grad():
                    feats = model.encode_text(tokens)
                    feats = feats / feats.norm(dim=-1, keepdim=True)
                _ingredients = ingredients
                _text_features = feats
    return _ingredients, _text_features


def warm_up() -> None:
    """모델과 텍스트 임베딩을 미리 불러온다 (서버 시작 시 호출용)."""
    _get_text_features()


def _open_image(image: Image.Image | str | Path) -> Image.Image:
    """입력을 RGB PIL 이미지로 바꾼다. 실패하면 한국어 ValueError."""
    if isinstance(image, Image.Image):
        return image.convert("RGB")
    if not isinstance(image, (str, Path)):
        raise ValueError(f"지원하지 않는 이미지 입력 형식입니다: {type(image).__name__}")

    path = Path(image)
    if not path.is_file():
        raise ValueError(f"이미지 파일을 찾을 수 없습니다: {path}")
    try:
        with Image.open(path) as img:
            img.load()  # 잘린/깨진 파일을 여기서 잡는다
            return img.convert("RGB")
    except (UnidentifiedImageError, OSError, SyntaxError) as e:
        raise ValueError(f"이미지 파일이 손상되었거나 읽을 수 없는 형식입니다: {path}") from e


def classify_image(image: Image.Image | str | Path, top_k: int = 3) -> list[dict[str, Any]]:
    """사진 1장에서 재료 후보 상위 top_k개를 돌려준다.

    Args:
        image: PIL 이미지 또는 이미지 파일 경로.
        top_k: 돌려줄 후보 수 (재료 수보다 크면 재료 수로 줄인다).

    Returns:
        [{"id": "green_onion", "ko": "대파", "score": 0.82}, ...]
        score는 전체 재료에 대한 softmax 확률이며 내림차순 정렬.

    Raises:
        ValueError: 이미지가 없거나 깨졌을 때, top_k가 1보다 작을 때.
    """
    if top_k < 1:
        raise ValueError(f"top_k는 1 이상이어야 합니다: {top_k}")
    pil_image = _open_image(image)  # 모델 로드 전에 입력부터 검사

    model, preprocess = _load_model()
    ingredients, text_features = _get_text_features()

    image_tensor = preprocess(pil_image).unsqueeze(0).to(DEVICE)
    with torch.no_grad():
        image_features = model.encode_image(image_tensor)
        image_features = image_features / image_features.norm(dim=-1, keepdim=True)
        logits = model.logit_scale.exp() * image_features @ text_features.T
        probs = logits.softmax(dim=-1)[0]

    k = min(top_k, len(ingredients))
    values, indices = probs.topk(k)
    return [
        {
            "id": ingredients[idx]["id"],
            "ko": ingredients[idx]["ko"],
            "score": round(float(score), 4),
        }
        for score, idx in zip(values.tolist(), indices.tolist())
    ]


def _main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("사용법: python -m ai.clip_classify 사진경로", file=sys.stderr)
        return 2
    try:
        results = classify_image(argv[0])
    except ValueError as e:
        print(f"오류: {e}", file=sys.stderr)
        return 1
    for rank, r in enumerate(results, start=1):
        print(f"{rank}. {r['ko']} ({r['id']}) - {r['score']:.2%}")
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
