"""POST /api/recognize 테스트 (모델은 가짜로 대체)."""

import tempfile
from collections.abc import Iterator
from io import BytesIO
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.main import app
from app.routers import recognize

FAKE_RESULT: list[dict[str, Any]] = [
    {"id": "egg", "ko": "달걀", "score": 0.92},
    {"id": "potato", "ko": "감자", "score": 0.05},
    {"id": "onion", "ko": "양파", "score": 0.03},
]


@pytest.fixture
def seen(monkeypatch: pytest.MonkeyPatch) -> list[Image.Image]:
    """가짜 분류 함수가 받은 이미지 목록."""
    images: list[Image.Image] = []

    def fake_classify(image: Image.Image) -> list[dict[str, Any]]:
        images.append(image)
        return FAKE_RESULT

    monkeypatch.setattr(recognize, "classify", fake_classify)
    return images


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, seen: list[Image.Image]) -> Iterator[TestClient]:
    monkeypatch.setenv("FRIDGE_DB", str(tmp_path / "test.sqlite3"))
    with TestClient(app) as test_client:
        yield test_client


def image_bytes(fmt: str, mode: str = "RGB", color: Any = "red", **save: Any) -> bytes:
    buf = BytesIO()
    Image.new(mode, (40, 20), color).save(buf, fmt, **save)
    return buf.getvalue()


def upload(client: TestClient, data: bytes, name: str = "a.jpg", mime: str = "image/jpeg") -> Any:
    return client.post("/api/recognize", files={"file": (name, data, mime)})


@pytest.mark.parametrize("fmt", ["JPEG", "PNG", "WEBP"])
def test_valid_image(client: TestClient, seen: list[Image.Image], fmt: str) -> None:
    response = upload(client, image_bytes(fmt))
    assert response.status_code == 200
    assert response.json() == FAKE_RESULT
    assert seen[0].mode == "RGB"


def test_mpo_phone_photo_is_accepted(client: TestClient) -> None:
    second = Image.new("RGB", (40, 20), "blue")
    data = image_bytes("MPO", save_all=True, append_images=[second])
    assert Image.open(BytesIO(data)).format == "MPO"
    assert upload(client, data).status_code == 200


def test_rgba_becomes_rgb_on_white(client: TestClient, seen: list[Image.Image]) -> None:
    data = image_bytes("PNG", mode="RGBA", color=(0, 0, 0, 0))
    assert upload(client, data, "a.png", "image/png").status_code == 200
    assert seen[0].mode == "RGB"
    assert seen[0].getpixel((0, 0)) == (255, 255, 255)


def test_exif_rotation_is_applied(client: TestClient, seen: list[Image.Image]) -> None:
    exif = Image.Exif()
    exif[0x0112] = 6  # 90도 회전
    assert upload(client, image_bytes("JPEG", exif=exif)).status_code == 200
    assert seen[0].size == (20, 40)


@pytest.mark.parametrize(
    "data",
    [b"this is not an image", b"", image_bytes("GIF"), image_bytes("PNG")[:50]],
    ids=["text", "empty", "gif", "truncated"],
)
def test_invalid_file_returns_400(client: TestClient, seen: list[Image.Image], data: bytes) -> None:
    # 이름과 Content-Type이 jpg여도 내용으로 거절해야 한다.
    response = upload(client, data)
    assert response.status_code == 400
    assert isinstance(response.json()["detail"], str)
    assert seen == []


def test_missing_file_returns_400(client: TestClient) -> None:
    assert client.post("/api/recognize").status_code == 400
    assert client.post("/api/recognize", files={"photo": ("a.jpg", b"x")}).status_code == 400


@pytest.mark.parametrize("extra", [1, 1024 * 1024], ids=["1byte_over", "1MB_over"])
def test_too_large_returns_413(client: TestClient, seen: list[Image.Image], extra: int) -> None:
    response = upload(client, b"0" * (recognize.MAX_FILE_SIZE + extra))
    assert response.status_code == 413
    assert "10MB" in response.json()["detail"]
    assert seen == []


def test_exactly_10mb_in_memory_only(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    def no_disk(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("업로드가 디스크 임시 파일로 저장되었습니다.")

    # SpooledTemporaryFile은 한도를 넘으면 이 함수로 실제 파일을 만든다.
    monkeypatch.setattr(tempfile, "TemporaryFile", no_disk)
    data = image_bytes("JPEG").ljust(recognize.MAX_FILE_SIZE, b"\0")
    assert upload(client, data).status_code == 200


def test_does_not_write_inventory(client: TestClient) -> None:
    assert upload(client, image_bytes("JPEG")).status_code == 200
    assert client.get("/api/inventory").json() == []


def test_model_loaded_once_at_startup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, seen: list[Image.Image]
) -> None:
    calls: list[int] = []
    monkeypatch.setenv("FRIDGE_DB", str(tmp_path / "test.sqlite3"))
    monkeypatch.setattr(recognize, "load_model", lambda: calls.append(1))
    with TestClient(app) as client:
        assert len(calls) == 1
        for _ in range(3):
            assert upload(client, image_bytes("JPEG")).status_code == 200
    assert len(calls) == 1
    assert len(seen) == 3


def test_model_load_failure_only_disables_recognize(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail() -> None:
        raise RuntimeError("가중치 없음")

    monkeypatch.setenv("FRIDGE_DB", str(tmp_path / "test.sqlite3"))
    monkeypatch.setattr(recognize, "load_model", fail)
    with TestClient(app) as client:
        assert upload(client, image_bytes("JPEG")).status_code == 503
        assert client.get("/api/inventory").status_code == 200
