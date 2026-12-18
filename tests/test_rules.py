from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import pytest
from app import db, tools

DETAILS = dict(name="Ria", city=" Surat ", monthly_bill=1500,
               roof_ownership="own", timeline="6 months")


@pytest.mark.parametrize("value, expected", [
    (3000, 3000), ("3000", 3000), ("3k", 3000), ("3K", 3000),
    ("₹4,500", 4500), ("Rs 4500", 4500), ("2.5k", 2500), ("1,500", 1500),
    ("1499", 1499), ("1500", 1500), ("", None), ("abc", None),
    ("3k or 4k", None), ("1,50", None), (-10, None), ("1.2.3", None)])
def test_bill(value, expected):
    assert tools.parse_bill(value) == expected


@pytest.mark.parametrize("bill,kw", [(1500, 1.7), (3000, 3.3), (4500, 5),
                                    (100, 1), (9900, 10), (2701, 3)])
def test_quote(bill, kw):
    result = tools.estimate_system(bill)
    assert result == dict(monthly_bill=bill, system_kw=kw,
                          price_min=round(55000*kw), price_max=round(65000*kw))


@pytest.mark.parametrize("changes,status", [
    ({}, "qualified"), (dict(timeline="3 months"), "qualified"),
    (dict(timeline="7 months"), "disqualified"), (dict(timeline=None), "qualifying"),
    (dict(timeline="maybe"), "qualifying"), (dict(roof_ownership="unknown"), "qualifying"),
    (dict(roof_ownership="rented"), "disqualified"), (dict(city="Pune"), "out_of_area"),
    (dict(monthly_bill=1499), "disqualified"), (dict(name=None), "qualified")])
def test_rules(changes, status):
    assert tools.evaluate_lead(DETAILS | changes) == status


def test_first_save():
    tools.save_lead_details("a", **DETAILS)
    assert db.get_lead("a")["name"] == "Ria"
    tools.save_lead_details("a", monthly_bill="unclear")
    assert db.get_lead("a")["monthly_bill"] == 1500


def qualify(phone):
    db.get_lead(phone)
    tools.save_lead_details(phone, **DETAILS)


def available():
    return {s["slot_id"]: s["when"] for s in tools.get_available_slots()["slots"]}


def test_time():
    assert "10:00 AM" in available()["S1"]
    assert "S2" not in available()


def test_expiry(monkeypatch):
    class Later(tools.datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 21, 10, 1, tzinfo=tools.IST)
    monkeypatch.setattr(tools, "datetime", Later)
    qualify("a")
    assert "S1" not in available() and "S3" in available()
    assert not tools.book_site_visit("a", "S1")["ok"]


def test_invalid_booking():
    assert not tools.book_site_visit("x", "fake")["ok"]
    assert not tools.book_site_visit("x", "S1")["ok"]


def test_race():
    for p in "ab":
        qualify(p)
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda p: tools.book_site_visit(p, "S1"), "ab"))
    assert sum(r["ok"] for r in results) == 1
    assert sum(l["visit_slot"] == "S1" for l in db.all_leads()) == 1
    assert "S1" not in available()


def test_restart(monkeypatch):
    qualify("a")
    original = getattr(tools, "SLOTS", [])
    fresh = [dict(s) for s in original]
    assert tools.book_site_visit("a", "S1")["ok"]
    monkeypatch.setattr(tools, "SLOTS", fresh, raising=False)
    db.init_db()
    assert "S1" not in available()
    assert not tools.book_site_visit("a", "S3")["ok"]
    assert db.get_lead("a")["visit_slot"] == "S1"
