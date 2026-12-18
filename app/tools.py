import re
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP

from app import db
from app.config import MIN_BILL, SERVICE_AREA

IST = timezone(timedelta(hours=5, minutes=30))


def parse_bill(text):
    """Turn whatever the customer typed into a monthly bill in rupees."""
    value = str(text).strip()
    if len(value) > 48:
        return None
    match = re.fullmatch(
        r"(?:rs\.?|inr|\u20b9)?\s*([0-9]+|[0-9]{1,3}(?:,[0-9]{3})+|"
        r"[0-9]{1,2}(?:,[0-9]{2})+,[0-9]{3})(\.[0-9]{1,3})?\s*(k)?",
        value, re.I,
    )
    if not match:
        return None
    whole, fraction, suffix = match.groups()
    amount = Decimal(whole.replace(",", "") + (fraction or "")) * (1000 if suffix else 1)
    if amount > 2**63 - 1 or amount != amount.to_integral_value():
        return None
    return int(amount)


def check_service_area(city):
    ok = city.strip().lower() in SERVICE_AREA
    return {"city": city, "in_service_area": ok}


def estimate_system(monthly_bill):
    bill = parse_bill(monthly_bill)
    if bill is None:
        return {"error": "could not read the bill amount"}
    kw = (Decimal(bill) / 900).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    kw = max(Decimal(1), min(Decimal(10), kw))
    return {
        "monthly_bill": bill,
        "system_kw": float(kw),
        "price_min": int(kw * 55000),
        "price_max": int(kw * 65000),
    }


def slot_time(slot):
    return datetime.strptime(slot["datetime"], "%Y-%m-%d %H:%M").replace(tzinfo=IST)


def format_slot(slot):
    return slot_time(slot).strftime("%A %d %B, %I:%M %p IST")


def get_available_slots():
    now = datetime.now(IST)
    with db.get_conn() as conn:
        rows = conn.execute("SELECT * FROM slots WHERE booked=0 ORDER BY datetime")
        return {"slots": [{"slot_id": s["slot_id"], "when": format_slot(s)}
                          for s in rows if slot_time(s) > now]}


def book_site_visit(phone, slot_id):
    with db.get_conn() as conn:
        conn.execute("BEGIN IMMEDIATE")
        lead = conn.execute("SELECT * FROM leads WHERE phone=?", (phone,)).fetchone()
        if not lead or lead["visit_slot"] or evaluate_lead(dict(lead)) != "qualified":
            return {"ok": False, "reason": "not eligible for a new visit"}
        slot = conn.execute("SELECT * FROM slots WHERE slot_id=?", (slot_id,)).fetchone()
        if not slot or slot_time(slot) <= datetime.now(IST):
            return {"ok": False, "reason": "unknown or expired slot"}
        if not conn.execute(
            "UPDATE slots SET booked=1 WHERE slot_id=? AND booked=0", (slot_id,)
        ).rowcount:
            return {"ok": False, "reason": "slot already booked"}
        conn.execute("UPDATE leads SET visit_slot=?, status='booked', updated_at=? WHERE phone=?",
                     (slot_id, db.now(), phone))
        return {"ok": True, "slot_id": slot_id, "when": format_slot(slot)}


def save_lead_details(phone, name=None, city=None, roof_ownership=None, monthly_bill=None, timeline=None):
    fields = {}
    for key, value in (("name", name), ("city", city), ("roof_ownership", roof_ownership),
                       ("timeline", timeline)):
        if value and value.strip():
            fields[key] = value.strip()
    if monthly_bill is not None:
        bill = parse_bill(monthly_bill)
        if bill is not None:
            fields["monthly_bill"] = bill
            fields["system_kw"] = estimate_system(bill)["system_kw"]
    if not fields and monthly_bill is None:
        return {"saved": [], "status": db.get_lead(phone)["status"]}
    lead = db.update_lead(phone, evaluate=evaluate_lead, **fields)
    result = {"saved": list(fields), "status": lead["status"]}
    if monthly_bill is not None and "monthly_bill" not in fields:
        result["error"] = "Please clarify the monthly bill."
    return result


def within_six_months(value):
    text = " ".join((value or "").lower().split())
    if text in {"now", "immediately", "asap", "this month", "next month"}:
        return True
    match = re.fullmatch(r"(?:within |in )?([0-9]{1,3})\s*(?:months?|mos?)", text)
    if match:
        return int(match[1]) <= 6
    if text in {"next year", "after 6 months", "one year", "1 year"}:
        return False
    return None


def evaluate_lead(lead):
    if lead.get("status") in ("booked", "handed_off"):
        return lead["status"]
    city = (lead.get("city") or "").strip().lower()
    roof = (lead.get("roof_ownership") or "").strip().lower()
    bill = lead.get("monthly_bill")
    timely = within_six_months(lead.get("timeline"))
    if city and city not in SERVICE_AREA:
        return "out_of_area"
    if roof in {"rented", "rent", "no", "tenant"} or timely is False:
        return "disqualified"
    if bill is not None and bill < MIN_BILL:
        return "disqualified"
    if city and roof in {"own", "owned", "owner", "yes", "i own the roof"} and bill is not None and timely:
        return "qualified"
    return "qualifying"


def handoff_to_human(phone, reason):
    db.update_lead(phone, status="handed_off")
    return {"ok": True, "message": "A SunNest advisor will call you shortly."}


TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "save_lead_details",
            "description": "Save any lead details the customer has shared. Call this whenever you learn something new.",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "city": {"type": "string"},
                    "roof_ownership": {"type": "string", "description": "own or rented"},
                    "monthly_bill": {"type": "string", "description": "monthly electricity bill as the customer said it"},
                    "timeline": {"type": "string", "description": "Use N months, immediately or unknown. Never guess."},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_service_area",
            "description": "Check whether SunNest serves a city.",
            "parameters": {
                "type": "object",
                "properties": {"city": {"type": "string"}},
                "required": ["city"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "estimate_system",
            "description": "Estimate system size and price range from the monthly bill.",
            "parameters": {
                "type": "object",
                "properties": {"monthly_bill": {"type": "string"}},
                "required": ["monthly_bill"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_available_slots",
            "description": "List free site visit slots.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "book_site_visit",
            "description": "Book a site visit slot for a qualified lead.",
            "parameters": {
                "type": "object",
                "properties": {"slot_id": {"type": "string"}},
                "required": ["slot_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "handoff_to_human",
            "description": "Hand the conversation to a human advisor.",
            "parameters": {
                "type": "object",
                "properties": {"reason": {"type": "string"}},
                "required": ["reason"],
            },
        },
    },
]


def run_tool(phone, name, args):
    if name == "save_lead_details":
        return save_lead_details(phone, **args)
    if name == "check_service_area":
        return check_service_area(**args)
    if name == "estimate_system":
        return estimate_system(**args)
    if name == "get_available_slots":
        if evaluate_lead(db.get_lead(phone)) != "qualified":
            return {"error": "qualification required"}
        return get_available_slots()
    if name == "book_site_visit":
        return book_site_visit(phone, **args)
    if name == "handoff_to_human":
        return handoff_to_human(phone, **args)
    return {"error": f"unknown tool {name}"}
