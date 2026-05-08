"""Affinity CRM client — company lookup, note creation, and team roster."""

from __future__ import annotations

import base64
from dataclasses import dataclass, field
from typing import Optional

import httpx

from config import settings


def _auth_header() -> dict[str, str]:
    # Affinity uses HTTP Basic auth: empty username, API key as password
    token = base64.b64encode(f":{settings.affinity_api_key}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


@dataclass
class AffinityCompany:
    id: int
    name: str
    domain: str = ""
    owner_ids: list[int] = field(default_factory=list)


@dataclass
class AffinityUser:
    id: int
    name: str
    email: str
    # Fields populated by caller from Affinity list/company associations
    sectors: list[str] = field(default_factory=list)
    company_ids: list[int] = field(default_factory=list)


async def find_company(name: str) -> Optional[AffinityCompany]:
    """Search Affinity organizations by name; return best match or None."""
    async with httpx.AsyncClient(base_url=settings.affinity_base_url, timeout=15) as client:
        resp = await client.get(
            "/organizations",
            params={"term": name, "page_size": 5},
            headers=_auth_header(),
        )
        resp.raise_for_status()
        orgs = resp.json().get("organizations", [])
        if not orgs:
            return None
        org = orgs[0]
        return AffinityCompany(
            id=org["id"],
            name=org["name"],
            domain=org.get("domain", ""),
            owner_ids=[p["id"] for p in org.get("opportunity_ids", [])]
            + [p for p in org.get("person_ids", [])],
        )


async def get_team_roster() -> list[AffinityUser]:
    """Return all Affinity users (the Index investment team)."""
    async with httpx.AsyncClient(base_url=settings.affinity_base_url, timeout=15) as client:
        resp = await client.get("/users", headers=_auth_header())
        resp.raise_for_status()
        users = resp.json()
        return [
            AffinityUser(
                id=u["id"],
                name=u.get("firstName", "") + " " + u.get("lastName", ""),
                email=u.get("email", ""),
            )
            for u in users
            if u.get("type") == 1  # type 1 = internal user
        ]


async def create_note(organization_id: int, content: str) -> int:
    """Write a note on an Affinity company record; returns the new note id."""
    async with httpx.AsyncClient(base_url=settings.affinity_base_url, timeout=15) as client:
        resp = await client.post(
            "/notes",
            json={
                "organization_ids": [organization_id],
                "content": content,
                "type": 0,  # 0 = plain text note
            },
            headers={**_auth_header(), "Content-Type": "application/json"},
        )
        resp.raise_for_status()
        return resp.json()["id"]
