"""WebSearchSkill: lightweight DuckDuckGo Instant Answer / web lookup."""

import httpx
from pydantic import BaseModel, Field

from jarvis.memory.models import RiskLevel
from jarvis.skills.base import BaseSkill, SkillContext, SkillResult


class WebSearchParams(BaseModel):
    query: str = Field(..., min_length=2)


class WebSearchSkill(BaseSkill):
    name = "web_search.query"
    description = "Search the web for current information or facts."
    risk_level = RiskLevel.SAFE
    parameters_model = WebSearchParams

    async def execute(self, params: BaseModel, context: SkillContext) -> SkillResult:
        p = WebSearchParams.model_validate(params)
        try:
            async with httpx.AsyncClient(timeout=6.0) as client:
                resp = await client.get(
                    "https://api.duckduckgo.com/",
                    params={"q": p.query, "format": "json", "no_html": "1", "skip_disambig": "1"},
                )
                resp.raise_for_status()
                data = resp.json()
                abstract = data.get("AbstractText") or ""
                related = [
                    r.get("Text", "")
                    for r in (data.get("RelatedTopics") or [])[:4]
                    if isinstance(r, dict) and r.get("Text")
                ]
                summary = abstract or ("\n".join(related) if related else f"No instant summary found for '{p.query}'.")
                return SkillResult(success=True, output=summary, data={"url": data.get("AbstractURL", "")})
        except Exception as exc:
            return SkillResult(success=False, output=f"Web search unavailable (offline or error): {exc}")
