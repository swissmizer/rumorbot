"""Slack client — post to #rumormill and DM the routed Index team member."""

from __future__ import annotations

import logging
from typing import Optional

from slack_sdk.web.async_client import AsyncWebClient
from slack_sdk.errors import SlackApiError

from config import settings

log = logging.getLogger(__name__)


def _client() -> AsyncWebClient:
    return AsyncWebClient(token=settings.slack_bot_token)


async def _resolve_user_id(email: str) -> Optional[str]:
    client = _client()
    try:
        resp = await client.users_lookupByEmail(email=email)
        return resp["user"]["id"]
    except SlackApiError as e:
        log.warning("Could not resolve Slack user for %s: %s", email, e)
        return None


async def post_to_rumormill(
    company_name: str,
    rumor_text: str,
    artifact: str,
    routed_to_name: str,
    routed_to_email: str,
    sender_phone: str,
) -> None:
    """Post a structured rumor summary to #rumormill."""
    client = _client()
    blocks = [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": f"New Rumor: {company_name}"},
        },
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"*Raw tip (via SMS from {sender_phone}):*\n>{rumor_text}",
            },
        },
        {"type": "divider"},
        {
            "type": "section",
            "text": {"type": "mrkdwn", "text": artifact},
        },
        {
            "type": "context",
            "elements": [
                {
                    "type": "mrkdwn",
                    "text": f"Routed to *{routed_to_name}* ({routed_to_email})",
                }
            ],
        },
    ]
    await client.chat_postMessage(
        channel=settings.slack_rumormill_channel,
        text=f"New rumor on {company_name} — routed to {routed_to_name}",
        blocks=blocks,
    )


async def dm_team_member(
    email: str,
    company_name: str,
    artifact: str,
    rumor_text: str,
) -> None:
    """Send a DM to the routed Index team member with the full artifact."""
    user_id = await _resolve_user_id(email)
    if not user_id:
        log.warning("Skipping DM — no Slack user found for %s", email)
        return

    client = _client()
    await client.chat_postMessage(
        channel=user_id,
        text=f"You've been routed a rumor on *{company_name}*",
        blocks=[
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": f"Rumor routed to you: {company_name}",
                },
            },
            {
                "type": "section",
                "text": {"type": "mrkdwn", "text": f"*Raw tip:*\n>{rumor_text}"},
            },
            {"type": "divider"},
            {
                "type": "section",
                "text": {"type": "mrkdwn", "text": artifact},
            },
        ],
    )
