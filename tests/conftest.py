from datetime import datetime
import pytest
from app import db, tools


class Clock(datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 12, 21, 9, 59, tzinfo=tools.IST).astimezone(tz)

    @classmethod
    def utcnow(cls):
        return cls(2026, 12, 21, 4, 29)


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.delenv("RENDER", raising=False)
    monkeypatch.setattr(db, "DATABASE_URL", "")
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setattr(tools, "datetime", Clock)
    if hasattr(tools, "SLOTS"):
        monkeypatch.setattr(tools, "SLOTS", [dict(s) for s in tools.SLOTS])
    db.init_db()
