"""Optional local integration check. Requires pgserver in the test environment only."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

import pgserver

from app import db, tools


class Clock(datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 12, 20, 10, tzinfo=tools.IST)


def race(phone):
    tools.save_lead_details(phone, city="Surat", monthly_bill="3k",
                            roof_ownership="own", timeline="4 months")
    claimed = db.claim("delivery", phone)
    reserved = tools.book_site_visit(phone, "S1")["ok"]
    return claimed, reserved


def main():
    tools.datetime = Clock
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "postgres"
        path.mkdir()
        server = pgserver.get_server(path)
        try:
            db.DATABASE_URL = server.get_uri()
            db.init_db()
            with ThreadPoolExecutor(2) as pool:
                results = list(pool.map(race, ["a", "b"]))
            assert [sum(group) for group in zip(*results)] == [1, 1]
            db.add_message("a", "user", "hello")
            db.init_db()
            assert db.get_history("a") == [{"role": "user", "content": "hello"}]
            assert sum(l["visit_slot"] == "S1" for l in db.all_leads()) == 1
            assert not db.claim("delivery", "a")
            assert "S1" not in [s["slot_id"] for s in tools.get_available_slots()["slots"]]
            print("Postgres claims, reservations, history and reinitialization passed")
        finally:
            server.cleanup()


if __name__ == "__main__":
    main()
