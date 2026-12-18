import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from app import agent, db

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app):
    db.init_db()
    yield


app = FastAPI(title="SunNest WhatsApp agent", lifespan=lifespan)


class IncomingMessage(BaseModel):
    message_id: str = Field(pattern=r"\S")
    from_: str = Field(alias="from")
    text: str
    timestamp: str


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse(url="/docs")


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/webhook/message")
def webhook(msg: IncomingMessage):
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
    return {"lead": db.get_lead(phone), "messages": db.get_history(phone)}
