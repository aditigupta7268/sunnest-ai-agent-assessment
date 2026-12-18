import re
from datetime import datetime, timedelta, timezone

from app import db
from app.config import MIN_BILL, SERVICE_AREA

IST = timezone(timedelta(hours=5, minutes=30))


def parse_bill(text):
    """Turn whatever the customer typed into a monthly bill in rupees."""
    match = re.search(r"\d+", str(text))
    return int(match.group()) if match else None


def check_service_area(city):
    ok = city.strip().lower() in SERVICE_AREA
    return {"city": city, "in_service_area": ok}


def estimate_system(monthly_bill):
    bill = parse_bill(monthly_bill)
    if bill is None:
        return {"error": "could not read the bill amount"}
    kw = max(1, min(10, bill // 900))
    kw = round(kw, 1)
    return {
        "monthly_bill": bill,
        "system_kw": kw,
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
    if name:
        fields["name"] = name
    if city:
        fields["city"] = city
    if roof_ownership:
        fields["roof_ownership"] = roof_ownership
    if monthly_bill is not None:
        fields["monthly_bill"] = parse_bill(monthly_bill)
    if timeline:
        fields["timeline"] = timeline
    db.update_lead(phone, **fields)
    lead = db.get_lead(phone)
    status = evaluate_lead(lead)
    db.update_lead(phone, status=status)
    return {"saved": list(fields), "status": status}


def evaluate_lead(lead):
    if lead.get("status") in ("booked", "handed_off"):
        return lead["status"]
    if lead.get("city") and lead["city"].strip().lower() not in SERVICE_AREA:
        return "out_of_area"
    if lead.get("roof_ownership") and lead["roof_ownership"].lower() in ("rented", "rent", "no"):
        return "disqualified"
    if lead.get("monthly_bill") is not None and lead["monthly_bill"] < MIN_BILL:
        return "disqualified"
    needed = ["name", "city", "roof_ownership", "monthly_bill", "timeline"]
    if all(lead.get(k) for k in needed):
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
                    "timeline": {"type": "string", "description": "when they want to install"},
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
