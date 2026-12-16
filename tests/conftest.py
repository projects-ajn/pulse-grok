import pytest


@pytest.fixture(autouse=True)
def no_real_redis(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PULSE_REDIS_URL", raising=False)
