"""Main orchestration: receive a raw rumor, run the full pipeline, return result."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import Optional

from llm import extractor, router as llm_router, artifact_writer
from services import affinity, parallel_ai, slack_notifier, twilio_messenger

log = logging.getLogger(__name__)


@dataclass
class RumorResult:
    company_name: str
    routed_to_name: str
    routed_to_email: str
    routing_reason: str
    affinity_note_id: Optional[int]
    sms_reply: str


async def process(raw_text: str, sender_phone: str) -> RumorResult:
    """
    Full pipeline for a single incoming rumor.
    Steps run in parallel where there are no data dependencies.
    """
    # Step 1: extract structured signal from raw text
    log.info("Extracting rumor signal from: %r", raw_text[:80])
    extracted = await extractor.extract(raw_text)
    company_name = extracted.company_name or "Unknown Company"
    log.info("Extracted: %s | type=%s | confidence=%s", company_name, extracted.rumor_type, extracted.confidence)

    # Step 2: run Affinity lookup + Parallel.ai research + team roster in parallel
    affinity_result, research, team = await asyncio.gather(
        _safe_affinity_lookup(company_name),
        _safe_parallel_research(company_name, extracted.rumor_summary),
        _safe_team_roster(),
    )

    # Step 3: routing decision + artifact writing in parallel (both depend on steps above)
    routing, artifact = await asyncio.gather(
        llm_router.decide_routing(extracted, team),
        artifact_writer.write_artifact(raw_text, extracted, research, affinity_result),
    )
    log.info("Routed to: %s (%s)", routing.routed_to_name, routing.routed_to_email)

    # Step 4: write Affinity note + Slack posts + SMS reply in parallel
    affinity_note_id, _, _ = await asyncio.gather(
        _safe_write_affinity_note(affinity_result, artifact.full_text),
        slack_notifier.post_to_rumormill(
            company_name=company_name,
            rumor_text=raw_text,
            artifact=artifact.full_text,
            routed_to_name=routing.routed_to_name,
            routed_to_email=routing.routed_to_email,
            sender_phone=sender_phone,
        ),
        slack_notifier.dm_team_member(
            email=routing.routed_to_email,
            company_name=company_name,
            artifact=artifact.full_text,
            rumor_text=raw_text,
        ),
    )

    sms_reply = twilio_messenger.build_reply(
        company_name=company_name,
        artifact_summary=artifact.sms_summary,
        routed_to_name=routing.routed_to_name,
    )

    return RumorResult(
        company_name=company_name,
        routed_to_name=routing.routed_to_name,
        routed_to_email=routing.routed_to_email,
        routing_reason=routing.routing_reason,
        affinity_note_id=affinity_note_id,
        sms_reply=sms_reply,
    )


# ── safe wrappers: log errors but never crash the pipeline ──────────────────

async def _safe_affinity_lookup(company_name: str):
    try:
        return await affinity.find_company(company_name)
    except Exception as e:
        log.warning("Affinity lookup failed for %r: %s", company_name, e)
        return None


async def _safe_parallel_research(company_name: str, rumor_hint: str):
    try:
        return await parallel_ai.research_company(company_name, rumor_hint)
    except Exception as e:
        log.warning("Parallel.ai research failed for %r: %s", company_name, e)
        from services.parallel_ai import CompanyResearch
        return CompanyResearch(
            company_name=company_name,
            summary="Research unavailable.",
            recent_signals="",
            key_investors="",
            raw={},
        )


async def _safe_team_roster():
    try:
        return await affinity.get_team_roster()
    except Exception as e:
        log.warning("Affinity team roster fetch failed: %s", e)
        return []


async def _safe_write_affinity_note(company, note_content: str):
    if not company:
        log.info("No Affinity company — skipping note write.")
        return None
    try:
        return await affinity.create_note(company.id, note_content)
    except Exception as e:
        log.warning("Affinity note write failed: %s", e)
        return None
