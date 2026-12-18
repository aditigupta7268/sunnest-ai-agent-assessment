"""Simulate the observed provider failure: quote a bill, then finish without saving."""
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from app import agent, main


def completion(name=None, fields=None):
    calls = []
    if name:
        fn = {"name": name, "arguments": json.dumps(fields)}
        calls.append(SimpleNamespace(id="c1", function=SimpleNamespace(**fn),
                                     model_dump=lambda: dict(id="c1", type="function", function=fn)))
    msg = SimpleNamespace(tool_calls=calls, content=None if calls else "price")
    return SimpleNamespace(choices=[SimpleNamespace(message=msg)])


def omission_provider(fields):
    def create(**params):
        if params["messages"][-1]["role"] == "tool":
            return completion()
        if (params.get("tool_choice") == "required" and
                [t["function"]["name"] for t in params["tools"]] == ["save_lead_details"]):
            return completion("save_lead_details", fields)
        return completion("estimate_system", {"monthly_bill": "3000"})
    return create


def send(client, mid, text):
    payload = {"message_id": mid, "from": "synthetic", "text": text, "timestamp": "2026-12-18"}
    result = client.post("/webhook/message", json=payload)
    assert result.status_code == 200
    return client.get("/leads/synthetic").json()["lead"]


@pytest.mark.parametrize("text, fields", [
    ("I am Ria in Surat. I own my roof, monthly bill 3k, installing in 3 months. Estimate cost.",
     dict(name="Ria", city="Surat", roof_ownership="own", monthly_bill="3k", timeline="3 months")),
    ("Dev here, based in Rajkot. Roof owner, Rs 4500 per month, target 5 months. Cost?",
     dict(name="Dev", city="Rajkot", roof_ownership="own", monthly_bill="4500", timeline="5 months")),
    ("My name is Neha", dict(name="Neha")),
    ("Vadodara", dict(city="Vadodara")),
    ("₹4,500", dict(monthly_bill="₹4,500")),
    ("Mera naam Kabir hai, main Surat se hoon", dict(name="Kabir", city="Surat")),
    ("मेरा बिजली बिल 2500 रुपये है", dict(monthly_bill="2500")),
    ("હું રાજકોટમાં રહું છું", dict(city="Rajkot")),
    ("My bill is 3k. Any discount?", dict(monthly_bill="3k")),
])
def test_groq_omission(monkeypatch, text, fields):
    monkeypatch.setattr(agent.client.chat.completions, "create", omission_provider(fields))
    with TestClient(main.app) as client:
        lead = send(client, "first", text)
        for key, value in fields.items():
            expected = agent.tools.parse_bill(value) if key == "monthly_bill" else value
            assert lead[key] == expected
        if len(fields) == 5:
            assert lead["status"] == "qualified"


def test_correction_keeps_other_fields(monkeypatch):
    with TestClient(main.app) as client:
        for mid, text, details in [
            ("a", "I'm Leena in Surat, own roof, bill 4k, within 3 months",
             dict(name="Leena", city="Surat", roof_ownership="own", monthly_bill="4k", timeline="3 months")),
            ("b", "Actually, make that 1200 rupees per month", dict(monthly_bill="1200")),
        ]:
            monkeypatch.setattr(agent.client.chat.completions, "create", omission_provider(details))
            lead = send(client, mid, text)
        assert (lead["name"], lead["city"], lead["monthly_bill"], lead["status"]) == (
            "Leena", "Surat", 1200, "disqualified")


def test_faq_does_not_force_save(monkeypatch):
    provider = Mock(return_value=completion())
    monkeypatch.setattr(agent.client.chat.completions, "create", provider)
    with TestClient(main.app) as client:
        assert send(client, "faq", "What is the panel warranty?")["name"] is None
    assert provider.call_args.kwargs["tool_choice"] == "auto"
