"""Extract structured info from a raw rumor text using Claude."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Optional

import anthropic

from config import settings

_client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)

_SYSTEM = """\
You are a signal extraction assistant for Index Ventures, a venture capital firm.
Your job is to parse short, informal rumor texts sent in by investors and extract
structured intelligence from them.

Always respond with valid JSON matching this schema exactly:
{
  "company_name": "<string — best guess at the company name, or null>",
  "founder_name": "<string — founder/person mentioned, or null>",
  "rumor_type": "<one of: fundraising | acquisition | product_launch | growth_signal | leadership_change | competitive_signal | other>",
  "rumor_summary": "<one crisp sentence summarising the rumor>",
  "confidence": "<high | medium | low — how clearly the rumor text conveys a signal>",
  "urgency": "<high | medium | low — how time-sensitive this rumor appears>"
}

Never include markdown fences or any text outside the JSON object."""


@dataclass
class ExtractedRumor:
    company_name: Optional[str]
    founder_name: Optional[str]
    rumor_type: str
    rumor_summary: str
    confidence: str
    urgency: str


async def extract(raw_text: str) -> ExtractedRumor:
    response = await _client.messages.create(
        model=settings.anthropic_model,
        max_tokens=512,
        system=[
            {
                "type": "text",
                "text": _SYSTEM,
                "cache_control": {"type": "ephemeral"},
            }
        ],
        messages=[{"role": "user", "content": raw_text}],
    )
    data = json.loads(response.content[0].text)
    return ExtractedRumor(
        company_name=data.get("company_name"),
        founder_name=data.get("founder_name"),
        rumor_type=data.get("rumor_type", "other"),
        rumor_summary=data.get("rumor_summary", raw_text),
        confidence=data.get("confidence", "medium"),
        urgency=data.get("urgency", "medium"),
    )
