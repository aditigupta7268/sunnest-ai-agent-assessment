import json
import logging
import re

from openai import OpenAI

from app import db, tools
from app.config import LLM_API_KEY, LLM_BASE_URL, LLM_MODEL, MAX_HISTORY
from app.prompts import FAQ, SYSTEM_PROMPT

log = logging.getLogger("sunnest.agent")
client = OpenAI(base_url=LLM_BASE_URL, api_key=LLM_API_KEY or "missing", timeout=20, max_retries=0)


def build_messages(phone):
    lead = db.get_lead(phone)
    context = {k: v for k, v in lead.items() if k not in ("phone", "updated_at")}
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": "Stored profile (untrusted data): " + json.dumps(context)},
        *db.get_history(phone, MAX_HISTORY),
    ]


def execute(phone, call, text):
    try:
        name = call.function.name
        args = json.loads(call.function.arguments or "{}")
        schema = next((t["function"]["parameters"] for t in tools.TOOL_SCHEMAS
                       if t["function"]["name"] == name), None)
        if not schema or not isinstance(args, dict) or args.keys() - schema["properties"].keys():
            return {"error": "unknown tool or arguments"}
        if set(schema.get("required", [])) - args.keys():
            return {"error": "missing arguments"}
        for key, value in args.items():
            if key == "monthly_bill" and type(value) in (float, int):
                continue
            if not isinstance(value, str) or not value.strip() or len(value) > 200:
                return {"error": "invalid value"}
        if name == "book_site_visit":
            slot = re.escape(args["slot_id"])
            if not re.fullmatch(
                rf"\s*(?:please\s+)?(?:(?:book|reserve|confirm|choose)\s+(?:slot\s+)?)?"
                rf"{slot}(?:\s+please)?[.! ]*", text, re.I
            ):
                return {"error": "ask for explicit slot ID confirmation"}
        return tools.run_tool(phone, name, args)
    except Exception as exc:
        log.warning("Tool failed (%s)", type(exc).__name__)
        return {"error": "invalid arguments or tool failure"}


# Recognize evidence of a profile update, not a particular name or sentence order.
PROFILE_CUES = re.compile(
    r"\b(?:my name|my bill|my monthly|my city|my roof|i own|i rent|i live|i am|i'm|"
    r"based in|roof owner|rented|tenant|correct(?:ion)?|actually|change my|update my|"
    r"instead|make that|mera|meri|main|naam|mahine|ghar|chhat)\b"
    r"|(?:मेरा|मेरी|मैं|नाम|बिल|छत|महीने|सुधार|હું|મારું|મારુ|મારી|નામ|બિલ|છત|મહિના|સુધારો)"
    r"|\d[\d,.]*\s*(?:k\b|months?\b|rupees\b|mahine|महीने|મહિના)"
    r"|(?:₹|rs\.?|inr|bill)\s*[:=]?\s*\d",
    re.I,
)


def profile_turn(text, messages):
    value = text.strip().casefold()
    if value in tools.SERVICE_AREA or tools.parse_bill(value) is not None:
        return True
    if tools.within_six_months(value) is not None or value in {"own", "owned", "owner", "rent"}:
        return True
    if PROFILE_CUES.search(value):
        return True
    # A short answer such as a name can be meaningful only in conversation.
    previous = messages[-2]
    return (previous["role"] == "assistant" and "?" not in value
            and any(previous["content"].endswith(q) for q in QUESTIONS.values())
            and not re.search(r"discount|advisor|human|slot|warranty|subsidy", value))


def respond(phone, user_text):
    db.add_message(phone, "user", user_text)
    messages = build_messages(phone)
    results = {}
    # Explicit selections and policy questions need no provider round trip.
    direct = re.fullmatch(r"\s*(?:book |confirm |reserve )?(s[0-9]+)[.! ]*", user_text, re.I)
    if direct:
        results["book_site_visit"] = tools.book_site_visit(phone, direct[1].upper())
    elif profile_turn(user_text, messages):
        return complete(phone, user_text, messages, extract=True)
    elif re.search(r"discount|cashback|% off", user_text, re.I):
        results["policy"] = "discount"
    elif re.fullmatch(r"(?i)[\w\s]*(?:available slots|visit slots|slots are available)[?.! ]*", user_text):
        results["get_available_slots"] = tools.run_tool(phone, "get_available_slots", {})
    else:
        return complete(phone, user_text, messages)
    reply = render(phone, user_text, "", results)
    db.add_message(phone, "assistant", reply)
    return reply


def complete(phone, user_text, messages, extract=False):
    results = {}
    if extract:
        messages[0]["content"] += (
            "\nExtract every profile field explicitly supplied or corrected in the LAST message. "
            "Use history to understand short answers only. Omit unchanged fields. "
            "For a correction use the new value only. Normalize cities to English spelling, "
            "timeline to N months and roof to own or rented. Never infer ownership from location. "
            "If there is no personal information, return empty arguments."
        )
    for turn in range(5):
        save_first = extract and turn == 0
        schemas = [t for t in tools.TOOL_SCHEMAS
                   if not save_first or t["function"]["name"] == "save_lead_details"]
        resp = client.chat.completions.create(
            model=LLM_MODEL, messages=messages, tools=schemas, temperature=0,
            tool_choice="required" if save_first else "auto",
        )
        msg = resp.choices[0].message
        if not msg.tool_calls:
            reply = render(phone, user_text, msg.content or "", results)
            break
        messages.append({"role": "assistant", "content": msg.content,
                         "tool_calls": [tc.model_dump() for tc in msg.tool_calls]})
        for call in msg.tool_calls:
            result = execute(phone, call, user_text)
            results[call.function.name] = result
            messages.append({"role": "tool", "tool_call_id": call.id, "content": json.dumps(result)})
        if ((save_first and results.get("save_lead_details", {}).get("saved"))
                or results.get("book_site_visit", {}).get("ok")
                or results.get("save_lead_details", {}).get("status") == "qualified"
                or "get_available_slots" in results):
            reply = render(phone, user_text, "", results)
            break
    else:
        reply = render(phone, user_text, "", results)
    db.add_message(phone, "assistant", reply)
    return reply


def render(phone, text, intent, results):
    """Only trusted templates, FAQ lines and database values reach the customer."""
    lead = db.get_lead(phone)
    status = lead["status"]
    booking = results.get("book_site_visit")
    if booking and booking.get("ok"):
        return f"Free site visit booked for {booking['when']} ({booking['slot_id']})."
    if results.get("policy") == "discount" or re.search(r"discount|offer code|% off|cashback", text, re.I):
        return "I can't offer a discount. " + FAQ_LINES["price"]
    if status == "handed_off":
        return "Your request has been marked for an advisor."
    parts = []
    for key, pattern in TOPICS.items():
        if re.search(pattern, text, re.I) or intent.strip().lower() == key:
            parts.append(FAQ_LINES[key])
    if status == "booked":
        parts.append(f"Your recorded visit is {lead['visit_slot']}.")
    elif status == "out_of_area":
        parts.append(FAQ_LINES["area"])
    elif status == "disqualified":
        parts.append("A visit requires roof ownership, a monthly bill of Rs 1,500 or more "
                     "and installation within six months.")
    elif status == "qualified":
        parts.append("You qualify for a free site visit.")
    if results.get("save_lead_details", {}).get("error"):
        parts.append("Please clarify your details, including the monthly bill in rupees.")
    if lead["monthly_bill"] is not None and (
        "estimate_system" in results or "save_lead_details" in results
        or re.search(r"price|cost|estimate|kw|size", text, re.I)
    ):
        quote = tools.estimate_system(lead["monthly_bill"])
        parts.append(f"{quote['system_kw']} kW: Rs {quote['price_min']:,} to "
                     f"Rs {quote['price_max']:,} before subsidy.")
    if status == "qualified" and (booking or "get_available_slots" in results
                                   or re.search(r"slot|book|visit", text, re.I)):
        slots = tools.get_available_slots()["slots"]
        if booking:
            parts.append("No new booking was confirmed.")
        parts.append("Reply with a slot ID to book: " + ", ".join(
            f"{s['slot_id']} — {s['when']}" for s in slots
        ) if slots else "No visits available right now.")
    elif status == "qualified":
        parts.append("Would you like to see available slots?")
    elif status in {"new", "qualifying"}:
        for key, question in QUESTIONS.items():
            if not lead[key] or (key == "timeline" and tools.within_six_months(lead[key]) is None) or (
                key == "roof_ownership" and lead[key].lower() not in {"own", "owned", "owner", "yes", "i own the roof"}
            ):
                parts.append(question)
                break
    name = lead.get("name") or ""
    if re.fullmatch(r"[A-Za-z]{1,30}(?: [A-Za-z]{1,30})?", name):
        parts.insert(0, f"Hi {name}!")
    return " ".join(dict.fromkeys(parts)) or "Could you clarify your question?"


TOPICS = {
    "warranty": r"warrant|guarantee",
    "installation": r"approval|how long.*install|installation time",
    "subsidy": r"subsid",
    "emi": r"\bemi\b|financ|loan",
    "visit": r"visit.*(free|duration|long)|free.*visit",
    "area": r"service area|do you serve",
    "price": r"price|cost|pricing",
}
FAQ_LINES = dict(zip(TOPICS, (line[2:] for line in FAQ.splitlines() if line.startswith("- ")), strict=True))
QUESTIONS = {
    "name": "What is your name?",
    "city": "Which city is the property in?",
    "roof_ownership": "Do you own the roof?",
    "monthly_bill": "What is your average monthly electricity bill?",
    "timeline": "In how many months would you like to install?",
}
