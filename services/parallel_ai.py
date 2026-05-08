"""Parallel.ai client — run a company research agent and return structured findings."""

from __future__ import annotations

from dataclasses import dataclass

import httpx

from config import settings


@dataclass
class CompanyResearch:
    company_name: str
    summary: str            # 2-3 sentence overview
    recent_signals: str     # recent funding, product, team news
    key_investors: str      # notable existing backers
    raw: dict               # full API response for debugging


async def research_company(company_name: str, rumor_hint: str = "") -> CompanyResearch:
    """
    Ask Parallel.ai to research a company and surface context relevant to
    the rumor. rumor_hint is a one-line description of the incoming rumor
    used to focus the research query.
    """
    query = f"Research {company_name}."
    if rumor_hint:
        query += f" Focus on information relevant to: {rumor_hint}"

    async with httpx.AsyncClient(base_url=settings.parallel_base_url, timeout=60) as client:
        resp = await client.post(
            "/v1/research",
            json={"query": query, "mode": "deep"},
            headers={
                "Authorization": f"Bearer {settings.parallel_api_key}",
                "Content-Type": "application/json",
            },
        )
        resp.raise_for_status()
        data = resp.json()

    # Parallel.ai returns a structured result; adapt field names if their schema differs
    result = data.get("result", data)
    return CompanyResearch(
        company_name=company_name,
        summary=result.get("summary", ""),
        recent_signals=result.get("recent_news", result.get("signals", "")),
        key_investors=result.get("investors", result.get("key_investors", "")),
        raw=data,
    )
