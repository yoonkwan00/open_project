import pytest

from app.routers import recognize


@pytest.fixture(autouse=True)
def skip_real_model_load(monkeypatch: pytest.MonkeyPatch) -> None:
    """웹 테스트에서 서버가 켜질 때마다 실제 CLIP 모델을 불러오지 않게 한다."""
    monkeypatch.setattr(recognize, "load_model", lambda: None)
