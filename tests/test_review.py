import os
import subprocess
import sys
from unittest.mock import Mock

import pytest

from app import agent, db, main, tools


def message(mid, text):
    return main.IncomingMessage(**{"message_id": mid, "from": "test", "text": text,
                                   "timestamp": "2026-12-18T00:00:00Z"})


def test_failed_and_interrupted_claim(monkeypatch):
    provider = Mock(side_effect=TimeoutError)
    monkeypatch.setattr(agent.client.chat.completions, "create", provider)
    event = message("a", "Hello")
    assert "retry" in main.webhook(event)["reply"]
    assert main.webhook(event)["reply"] is None
    assert db.claim("b", "test")
    db.init_db()
    assert main.webhook(message("b", "Hi"))["reply"] is None
    assert provider.call_count == 1
    assert len(db.get_history("test")) == 2


def test_duplicate_booking_and_policy(monkeypatch):
    provider = Mock(side_effect=AssertionError)
    monkeypatch.setattr(agent.client.chat.completions, "create", provider)
    tools.save_lead_details("test", city="Surat", monthly_bill="3k",
                            roof_ownership="own", timeline="3 months")
    assert main.webhook(message("a", "Give me a discount"))["lead_status"] == "qualified"
    event = message("b", "Book S1")
    assert "10:00 AM IST" in main.webhook(event)["reply"]
    assert main.webhook(event) == {"reply": None, "lead_status": "booked"}
    assert db.get_lead("test")["visit_slot"] == "S1"
    provider.assert_not_called()


@pytest.mark.parametrize("amount,expected", [("1,23,456", 123456), ("3.25k", 3250),
                                              ("Rs. 4,500.00", 4500), ("1e5", None)])
def test_amounts(amount, expected):
    assert tools.parse_bill(amount) == expected


def test_replay_cannot_create_another_lead():
    main.webhook(message("same-id", "discount"))
    replay = message("same-id", "Book S1").model_copy(update={"from_": "other"})
    assert main.webhook(replay)["reply"] is None
    assert [lead["phone"] for lead in db.all_leads()] == ["test"]


def test_connection_scope():
    import sqlite3
    with db.get_conn() as conn:
        assert conn.execute("SELECT 1").fetchone()[0] == 1
    with pytest.raises(sqlite3.ProgrammingError):
        conn.execute("SELECT 1")


def test_rollback_on_lead_failure():
    import sqlite3
    tools.save_lead_details("test", city="Surat", monthly_bill=3000,
                            roof_ownership="own", timeline="3 months")
    with db.get_conn() as conn:
        conn.execute("""CREATE TRIGGER reject BEFORE UPDATE ON leads
                        BEGIN SELECT RAISE(ABORT, 'test failure'); END""")
    with pytest.raises(sqlite3.IntegrityError):
        tools.book_site_visit("test", "S1")
    assert db.get_lead("test")["visit_slot"] is None
    assert "S1" in [s["slot_id"] for s in tools.get_available_slots()["slots"]]


def test_workers():
    # Fresh interpreters share only the SQLite path, never the Python module state.
    script = """
import sys
from datetime import datetime
from app import db, tools
class Clock(datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 12, 20, 23, 59, tzinfo=tools.IST)
tools.datetime = Clock
db.init_db()
phone = sys.argv[1]
tools.save_lead_details(phone, city='Surat', monthly_bill='3k',
                        roof_ownership='own', timeline='3 months')
print(int(db.claim('same', phone)), int(tools.book_site_visit(phone, 'S1')['ok']))
"""
    workers = [subprocess.Popen([sys.executable, "-B", "-c", script, p],
                                env=dict(os.environ, DB_PATH=db.DB_PATH),
                                stdout=subprocess.PIPE, text=True) for p in "ab"]
    rows = [list(map(int, w.communicate(timeout=60)[0].split())) for w in workers]
    assert all(w.returncode == 0 for w in workers)
    assert [sum(col) for col in zip(*rows)] == [1, 1]
    db.init_db()
    assert sum(l["visit_slot"] == "S1" for l in db.all_leads()) == 1
