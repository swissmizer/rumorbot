"""Twilio client — send SMS replies back to rumor submitters."""

from __future__ import annotations

from twilio.rest import Client

from config import settings


def _client() -> Client:
    return Client(settings.twilio_account_sid, settings.twilio_auth_token)


def send_sms(to: str, body: str) -> str:
    """Send an SMS; returns the Twilio message SID."""
    msg = _client().messages.create(
        from_=settings.twilio_phone_number,
        to=to,
        body=body,
    )
    return msg.sid


def build_reply(company_name: str, artifact_summary: str, routed_to_name: str) -> str:
    """
    Build the SMS reply sent back to the investor.
    Kept under 320 chars to avoid splitting into multiple SMS segments
    where possible; longer artifacts are truncated gracefully.
    """
    header = f"Got it! Rumor on {company_name} received.\n\n"
    footer = f"\n\nRouted to: {routed_to_name} at Index."
    budget = 320 - len(header) - len(footer)
    body = artifact_summary[:budget] if len(artifact_summary) > budget else artifact_summary
    return header + body + footer
