"""Write the final structured rumor artifact using Claude + Parallel.ai research."""

from __future__ import annotations

from dataclasses import dataclass

import anthropic

from config import settings
from llm.extractor import ExtractedRumor
from services.affinity import AffinityCompany
from services.parallel_ai import CompanyResearch

_client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)

_SYSTEM = """\
You are an investment intelligence analyst at Index Ventures. Your job is to
synthesize a raw investor rumor with background research into a crisp,
actionable artifact for the investment team.

Write in a direct, professional VC style. No fluff. No hedging.

Output two sections separated by "---":

Section 1 — FULL ARTIFACT (for Slack and Affinity note, markdown formatted):
- **Signal**: one-line restatement of the rumor
- **Company context**: 2-3 sentences from research
- **Recent signals**: notable recent news or traction data
- **Key investors**: existing backers worth noting
- **Why it matters**: 1-2 sentences on why Index should care
- **Confidence**: high/medium/low with brief rationale

Section 2 — SMS SUMMARY (plain text, under 200 chars):
A single crisp sentence suitable for an SMS reply to the person who sent the rumor.

Do not include any text outside these two sections."""


@dataclass
class RumorArtifact:
    full_text: str    # markdown, for Slack and Affinity
    sms_summary: str  # plain text, for SMS reply


async def write_artifact(
    raw_rumor: str,
    extracted: ExtractedRumor,
    research: CompanyResearch,
    company: AffinityCompany | None,
) -> RumorArtifact:
    affinity_context = (
        f"Company found in Affinity: {company.name} (id={company.id}, domain={company.domain})"
        if company
        else "Company not yet in Affinity."
    )

    prompt = f"""Raw rumor received via SMS:
"{raw_rumor}"

Extracted signal:
- Company: {extracted.company_name or 'unknown'}
- Founder: {extracted.founder_name or 'unknown'}
- Type: {extracted.rumor_type}
- Summary: {extracted.rumor_summary}
- Confidence: {extracted.confidence} | Urgency: {extracted.urgency}

Affinity CRM: {affinity_context}

Parallel.ai research:
Company overview: {research.summary or 'Not available'}
Recent signals: {research.recent_signals or 'Not available'}
Key investors: {research.key_investors or 'Not available'}

Write the artifact."""

    response = await _client.messages.create(
        model=settings.anthropic_model,
        max_tokens=1024,
        system=[
            {
                "type": "text",
                "text": _SYSTEM,
                "cache_control": {"type": "ephemeral"},
            }
        ],
        messages=[{"role": "user", "content": prompt}],
    )

    output = response.content[0].text
    parts = output.split("---", 1)
    full_text = parts[0].strip()
    sms_summary = parts[1].strip() if len(parts) > 1 else extracted.rumor_summary

    return RumorArtifact(full_text=full_text, sms_summary=sms_summary)
