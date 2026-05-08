"""FastAPI application — Twilio SMS webhook entry point."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, Form, HTTPException, Request, Response, status
from twilio.request_validator import RequestValidator

import processor
from config import settings
from services.twilio_messenger import send_sms

logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
)
log = logging.getLogger(__name__)

_twilio_validator = RequestValidator(settings.twilio_auth_token)


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("Rumorbot starting up on port %s", settings.port)
    yield
    log.info("Rumorbot shutting down")


app = FastAPI(title="Rumorbot", lifespan=lifespan)


def _verify_twilio_signature(request: Request, form_data: dict) -> None:
    """Reject requests that don't carry a valid Twilio signature."""
    signature = request.headers.get("X-Twilio-Signature", "")
    url = str(request.url)
    if not _twilio_validator.validate(url, form_data, signature):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid Twilio signature")


@app.post("/webhook/sms")
async def sms_webhook(
    request: Request,
    Body: str = Form(...),
    From: str = Form(...),
    To: str = Form(...),
):
    """
    Twilio calls this endpoint when an SMS arrives at the rumorbot number.
    We process the rumor asynchronously, then reply to the sender via Twilio SDK
    (rather than a TwiML response) so the HTTP response is returned quickly.
    """
    form_data = dict(await request.form())
    _verify_twilio_signature(request, form_data)

    raw_text = Body.strip()
    sender = From
    log.info("SMS from %s: %r", sender, raw_text[:120])

    if not raw_text:
        return Response(content='<?xml version="1.0"?><Response></Response>', media_type="text/xml")

    try:
        result = await processor.process(raw_text, sender)
        send_sms(to=sender, body=result.sms_reply)
        log.info("Processed rumor on %s — routed to %s", result.company_name, result.routed_to_name)
    except Exception as e:
        log.exception("Pipeline failed for %s: %s", sender, e)
        send_sms(
            to=sender,
            body="Got your rumor — we hit a snag processing it but the team has been notified. Thanks!",
        )

    # Return empty TwiML so Twilio doesn't also send a default reply
    return Response(
        content='<?xml version="1.0"?><Response></Response>',
        media_type="text/xml",
    )


@app.get("/health")
async def health():
    return {"status": "ok"}


if __name__ == "__main__":
    uvicorn.run("main:app", host=settings.host, port=settings.port, reload=settings.debug)
