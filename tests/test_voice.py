import json
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace as Obj
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from app import agent, db, main, tools

PHONE = "+910000000041"
DETAILS = dict(name="Diya", city="Surat", roof_ownership="own",
               monthly_bill="3k", timeline="4 months")


@pytest.fixture
def client():
    with TestClient(main.app) as api:
        yield api


def post(client, mid, text, phone=PHONE):
    return client.post("/webhook/message", json={
        "message_id": mid, "text": text, "from": phone, "timestamp": "2026-12-18T00:00:00Z"
    })


def test_voice_page(client):
    r = client.get("/voice")
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]
    for part in ("Start Call", "End Call", "SpeechRecognition", "speechSynthesis",
                 "/webhook/message", "crypto.randomUUID", "Mute microphone", 'role="log"'):
        assert part in r.text
    assert "LLM_API_KEY" not in r.text


@pytest.mark.parametrize("first,second", [("text.1", "voice.2"), ("voice.1", "text.2")])
def test_continuity(client, monkeypatch, first, second):
    fn = dict(name="save_lead_details", arguments=json.dumps(DETAILS))
    call = Obj(function=Obj(**fn), id="1", model_dump=lambda: dict(id="1", type="function", function=fn))
    model = Mock(return_value=Obj(choices=[Obj(message=Obj(tool_calls=[call], content=None))]))
    monkeypatch.setattr(agent.client.chat.completions, "create", model)
    intro = "My name is Diya in Surat. I own my roof, bill 3k, installing in 4 months."
    assert post(client, first, intro, "00000 00041").json()["lead_status"] == "qualified"
    db.init_db()
    assert post(client, first, intro).json() == {"reply": None, "lead_status": "qualified"}
    assert "S1" in post(client, second, "Available slots", "+91 00000-00041").json()["reply"]
    assert model.call_count == 1
    detail = client.get("/leads/" + PHONE).json()
    assert detail["lead"]["name"] == "Diya" and detail["lead"]["system_kw"] == 3.3
    assert len(detail["messages"]) == 4 and detail["messages"][0]["content"] == intro
    assert client.get("/leads").json() == [detail["lead"]]


def test_legacy_phone(client):
    tools.save_lead_details("0000000041", **DETAILS)
    assert post(client, "voice.3", "Book S1").json()["lead_status"] == "booked"
    assert client.get("/leads/0000000041").json()["lead"]["visit_slot"] == "S1"
    assert len(db.all_leads()) == 1


def test_cross_channel_race(client):
    requests = [("voice.4", PHONE), ("text.4", "+910000000042")]
    for _, number in requests:
        tools.save_lead_details(number, **DETAILS)
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda pair: post(client, pair[0], "Book S1", pair[1]).json(), requests))
    assert sum(r["lead_status"] == "booked" for r in results) == 1
    db.init_db()
    assert sum(row["visit_slot"] == "S1" for row in db.all_leads()) == 1
    for mid, number in requests:
        assert post(client, mid, "Book S1", number).json()["reply"] is None
        assert len(db.get_history(number)) == 2
    assert "S1" not in {s["slot_id"] for s in tools.get_available_slots()["slots"]}


@pytest.mark.parametrize("phone,text", [("bad", "hello"), (" ", "hello"), (PHONE, "  ")])
def test_invalid_voice(client, phone, text):
    assert post(client, "voice.invalid", text, phone).status_code == 422
    assert not db.all_leads()


def test_voice_timeout(client, monkeypatch):
    model = Mock(side_effect=TimeoutError)
    monkeypatch.setattr(agent.client.chat.completions, "create", model)
    assert "retry" in post(client, "voice.timeout", "hello").json()["reply"]
    assert post(client, "voice.timeout", "hello").json()["reply"] is None
    model.assert_called_once()
