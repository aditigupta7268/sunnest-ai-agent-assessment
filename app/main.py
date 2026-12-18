import logging
import re
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, RedirectResponse
from pydantic import BaseModel, Field

from app import agent, db

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app):
    db.init_db()
    yield


app = FastAPI(title="SunNest WhatsApp agent", lifespan=lifespan)


def normalize_phone(value):
    """Canonicalize Indian mobile numbers, preserving non-phone provider IDs."""
    compact = re.sub(r"[\s()-]", "", value)
    match = re.fullmatch(r"(?:(?:\+?91|0091|0))?([0-9]{10})", compact)
    return "+91" + match[1] if match else value.strip()


class IncomingMessage(BaseModel):
    message_id: str = Field(pattern=r"\S")
    from_: str = Field(alias="from", pattern=r"\S")
    text: str = Field(pattern=r"\S")
    timestamp: str

    def model_post_init(self, __context):
        self.from_ = normalize_phone(self.from_)
        if self.message_id.startswith("voice."):
            if not re.fullmatch(r"\+91[0-9]{10}", self.from_):
                raise ValueError("Enter a ten-digit Indian phone number")


@app.get("/voice", include_in_schema=False)
def voice():
    return FileResponse(Path(__file__).with_name("voice.html"), media_type="text/html")



@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse(url="/docs")


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/webhook/message")
def webhook(msg: IncomingMessage):
    msg.from_ = db.existing_phone(msg.from_)
    if not db.claim(msg.message_id, msg.from_):
        return {"reply": None, "lead_status": db.delivery_status(msg.message_id, msg.from_)}

    try:
        reply = agent.respond(msg.from_, msg.text)
    except Exception as exc:
        log.error("Message failed (%s)", type(exc).__name__)
        db.finish(msg.message_id, "failed")
        reply = "I couldn't finish that request. Please send a new message to retry."
        db.add_message(msg.from_, "assistant", reply)
    else:
        db.finish(msg.message_id, "done")
    lead = db.get_lead(msg.from_)
    return {"reply": reply, "lead_status": lead["status"]}


@app.get("/leads")
def leads():
    return db.all_leads()


@app.get("/leads/{phone}")
def lead_detail(phone: str):
    phone = db.existing_phone(normalize_phone(phone))
    return {"lead": db.get_lead(phone), "messages": db.get_history(phone)}
