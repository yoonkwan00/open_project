"""사진 인식 API.

업로드된 사진을 메모리에서만 처리해 재료 후보 상위 3개를 돌려준다.
DB에는 저장하지 않는다 (저장은 사용자가 후보를 고른 뒤 POST /api/inventory).
"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from io import BytesIO
from typing import Any

from fastapi import APIRouter, FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from PIL import Image, ImageOps
from pydantic import BaseModel
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

logger = logging.getLogger("uvicorn.error")

TOP_K = 3
MAX_FILE_SIZE = 10 * 1024 * 1024  # script.js의 AI_MAX_FILE_SIZE와 같은 값
MAX_BODY_SIZE = MAX_FILE_SIZE + 64 * 1024  # multipart 경계/헤더 여유분
ALLOWED_FORMATS = ("JPEG", "PNG", "WEBP")

TOO_LARGE_MESSAGE = "이미지 파일은 10MB 이하여야 합니다."


class Candidate(BaseModel):
    id: str
    ko: str
    score: float


def load_model() -> None:
    """CLIP 모델과 텍스트 임베딩을 미리 불러온다."""
    # torch가 없는 환경에서도 나머지 웹 기능은 쓸 수 있게 여기서 import한다.
    from ai.clip_classify import warm_up

    warm_up()


def classify(image: Image.Image) -> list[dict[str, Any]]:
    from ai.clip_classify import classify_image

    return classify_image(image, top_k=TOP_K)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """서버 시작 시 모델을 한 번 불러온다. 실패해도 서버는 켜진다."""
    app.state.recognize_ready = False
    try:
        await run_in_threadpool(load_model)
        app.state.recognize_ready = True
    except Exception:
        logger.exception("CLIP 모델을 불러오지 못했습니다. 사진 인식 API만 비활성화됩니다.")
    yield


router = APIRouter(prefix="/api", tags=["사진 인식"], lifespan=lifespan)


async def _read_body(request: Request) -> bytes:
    """본문을 메모리로 읽되, 한도를 넘는 순간 413으로 중단한다."""
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_BODY_SIZE:
            raise HTTPException(413, TOO_LARGE_MESSAGE)
    return bytes(body)


async def _read_upload(request: Request) -> bytes:
    """multipart의 "file" 필드를 꺼낸다.

    FastAPI 기본 UploadFile은 1MB를 넘으면 디스크에 임시 파일을 만든다.
    사진을 메모리에서만 다루기 위해 spool 한도를 높인 파서를 직접 쓴다.
    """
    if not request.headers.get("content-type", "").lower().startswith("multipart/form-data"):
        raise HTTPException(400, "multipart/form-data 형식으로 이미지를 보내 주세요.")

    body = await _read_body(request)

    async def stream() -> AsyncIterator[bytes]:
        yield body
        yield b""

    parser = MultiPartParser(request.headers, stream())
    parser.spool_max_size = MAX_BODY_SIZE
    try:
        form = await parser.parse()
    except MultiPartException as e:
        raise HTTPException(400, "업로드 요청 형식이 올바르지 않습니다.") from e

    try:
        upload = form.get("file")
        if not isinstance(upload, UploadFile):
            raise HTTPException(400, "이미지 파일(file)이 없습니다.")
        data = await upload.read()
    finally:
        await form.close()

    if not data:
        raise HTTPException(400, "비어 있는 이미지 파일입니다.")
    if len(data) > MAX_FILE_SIZE:
        raise HTTPException(413, TOO_LARGE_MESSAGE)
    return data


def _decode_image(data: bytes) -> Image.Image:
    """파일 내용으로 형식을 확인하고 RGB 이미지로 바꾼다."""
    try:
        # 확장자나 Content-Type이 아니라 실제 내용을 기준으로 판별한다.
        with Image.open(BytesIO(data), formats=ALLOWED_FORMATS) as opened:
            image = ImageOps.exif_transpose(opened)  # 휴대폰 사진 회전 반영
            if not image.has_transparency_data:
                return image.convert("RGB")
            rgba = image.convert("RGBA")
            background = Image.new("RGB", rgba.size, "white")
            background.paste(rgba, mask=rgba.getchannel("A"))
            return background
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as e:
        raise HTTPException(400, "읽을 수 있는 JPG, PNG, WEBP 이미지가 아닙니다.") from e


def _recognize(data: bytes) -> list[dict[str, Any]]:
    return classify(_decode_image(data))


@router.post(
    "/recognize",
    response_model=list[Candidate],
    responses={
        400: {"description": "이미지가 없거나 JPG/PNG/WEBP가 아님"},
        413: {"description": "10MB 초과"},
        503: {"description": "모델을 사용할 수 없음"},
    },
    # 본문을 직접 파싱하므로 /docs에 업로드 칸이 보이도록 명시한다.
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "multipart/form-data": {
                    "schema": {
                        "type": "object",
                        "required": ["file"],
                        "properties": {"file": {"type": "string", "format": "binary"}},
                    }
                }
            },
        }
    },
)
async def recognize(request: Request) -> list[dict[str, Any]]:
    data = await _read_upload(request)
    if not request.app.state.recognize_ready:
        raise HTTPException(503, "사진 인식 모델을 사용할 수 없습니다. 재료를 직접 선택해 주세요.")
    # 디코딩과 추론은 오래 걸리므로 다른 요청을 막지 않게 스레드에서 실행한다.
    return await run_in_threadpool(_recognize, data)
