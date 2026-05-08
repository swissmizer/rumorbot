"""Decide which Index team member should receive a rumor using Claude."""

from __future__ import annotations

import json
from dataclasses import dataclass

import anthropic

from config import settings
from llm.extractor import ExtractedRumor
from services.affinity import AffinityUser

_client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)

_SYSTEM = """\
You are a routing assistant for Index Ventures. Given a structured rumor and a
list of Index team members, decide who is the single best person to receive this
rumor based on their sector coverage, portfolio, and the nature of the signal.

Respond with valid JSON only:
{
  "routed_to_id": <integer — the id field of the chosen team member>,
  "routed_to_name": "<name of chosen team member>",
  "routed_to_email": "<email of chosen team member>",
  "routing_reason": "<one sentence explaining why this person>"
}

If the roster is empty, use: {"routed_to_id": -1, "routed_to_name": "Unassigned", "routed_to_email": "", "routing_reason": "No team roster available."}
Never output anything outside the JSON object."""


@dataclass
class RoutingDecision:
    routed_to_id: int
    routed_to_name: str
    routed_to_email: str
    routing_reason: str


async def decide_routing(
    rumor: ExtractedRumor,
    team: list[AffinityUser],
) -> RoutingDecision:
    roster_text = "\n".join(
        f"- id={m.id}, name={m.name}, email={m.email}, sectors={m.sectors or 'unknown'}"
        for m in team
    ) or "No team members found."

    prompt = f"""Rumor details:
- Company: {rumor.company_name or 'unknown'}
- Founder: {rumor.founder_name or 'unknown'}
- Type: {rumor.rumor_type}
- Summary: {rumor.rumor_summary}
- Confidence: {rumor.confidence}
- Urgency: {rumor.urgency}

Index team roster:
{roster_text}

Who should receive this rumor?"""

    response = await _client.messages.create(
        model=settings.anthropic_model,
        max_tokens=256,
        system=[
            {
                "type": "text",
                "text": _SYSTEM,
                "cache_control": {"type": "ephemeral"},
            }
        ],
        messages=[{"role": "user", "content": prompt}],
    )
    data = json.loads(response.content[0].text)
    return RoutingDecision(
        routed_to_id=data.get("routed_to_id", -1),
        routed_to_name=data.get("routed_to_name", "Unassigned"),
        routed_to_email=data.get("routed_to_email", ""),
        routing_reason=data.get("routing_reason", ""),
    )
