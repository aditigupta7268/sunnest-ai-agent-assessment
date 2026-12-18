"""Live Groq profile persistence checks with synthetic leads and a temporary DB."""
from datetime import datetime, timezone
from uuid import uuid4

import httpx

from scripts.smoke import run_local


def check_profiles(base):
    with httpx.Client(base_url=base, timeout=120) as client:
        import time
        for _ in range(60):
            try:
                if client.get("/health").is_success:
                    break
            except httpx.ConnectError:
                time.sleep(1)

        def turn(phone, text, expected):
            body = {"message_id": uuid4().hex, "from": phone, "text": text,
                    "timestamp": datetime.now(timezone.utc).isoformat()}
            response = client.post("/webhook/message", json=body).raise_for_status().json()
            detail = client.get("/leads/" + phone).raise_for_status().json()
            actual = {key: detail["lead"][key] for key in expected}
            print(ascii(actual), flush=True)
            assert actual == expected, "unexpected persisted profile"
            assert response["lead_status"] == actual["status"]
            assert detail["messages"][-2]["content"] == text

        turn("+910000000010",
             "I am Ria in Surat. I own my roof, monthly bill 3k, installing in 3 months. Estimate cost.",
             dict(name="Ria", city="Surat", roof_ownership="own", monthly_bill=3000,
                  timeline="3 months", system_kw=3.3, status="qualified"))
        phone = "+910000000011"
        turn(phone, "Mera naam Kavya hai, main Rajkot se hoon.",
             dict(name="Kavya", city="Rajkot", monthly_bill=None, roof_ownership=None,
                  timeline=None, status="qualifying"))
        turn(phone, "मेरी अपनी छत है। मेरा बिजली बिल 4500 रुपये है।",
             dict(name="Kavya", city="Rajkot", monthly_bill=4500, roof_ownership="own",
                  timeline=None, status="qualifying"))
        turn(phone, "હું 4 મહિનામાં સોલાર લગાવવા માંગુ છું.",
             dict(name="Kavya", city="Rajkot", monthly_bill=4500, roof_ownership="own",
                  timeline="4 months", system_kw=5.0, status="qualified"))
        turn(phone, "Correction: my monthly electricity bill is actually 1200 rupees.",
             dict(name="Kavya", city="Rajkot", monthly_bill=1200, roof_ownership="own",
                  timeline="4 months", system_kw=1.3, status="disqualified"))
        print("All five persisted profiles verified via HTTP")


if __name__ == "__main__":
    run_local(check_profiles)
