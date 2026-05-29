"""
Browser Agent — web navigation, search, and data extraction specialist.
Uses Playwright for browser automation when available.
"""

import logging
from typing import Optional

from app.llm.nim_client import nim_client

logger = logging.getLogger(__name__)

BROWSER_SYSTEM_PROMPT = """You are a web research specialist.
You analyze web content, extract structured data, and provide insights.

When you cannot access the web directly, provide:
- What you would search for
- Expected data structure
- Analysis methodology"""


class BrowserAgent:
    """Browser automation agent for web tasks."""

    async def execute(self, task: str, context: str = "") -> str:
        """Execute a browser/web research task."""
        full_prompt = task + context

        response = await nim_client.get_response(
            prompt=full_prompt,
            system_prompt=BROWSER_SYSTEM_PROMPT,
        )
        return response

    async def search(self, query: str) -> str:
        """Simulate a web search."""
        response = await nim_client.get_response(
            prompt=f"Search for: {query}\n\nProvide a summary of what would be found.",
            system_prompt=BROWSER_SYSTEM_PROMPT,
        )
        return response

    async def analyze_page(self, url: str, content: str) -> str:
        """Analyze the content of a web page."""
        response = await nim_client.get_response(
            prompt=f"""Analyze this web page content from {url}:

{content[:3000]}

Extract:
- Main topic/purpose
- Key information
- Data points
- Links and references""",
            system_prompt=BROWSER_SYSTEM_PROMPT,
        )
        return response

    async def extract_data(self, content: str, schema: Optional[dict] = None) -> str:
        """Extract structured data from web content."""
        schema_str = f"\nTarget schema: {schema}" if schema else ""
        response = await nim_client.get_response(
            prompt=f"""Extract structured data from this content:{schema_str}

Content:
{content[:3000]}""",
            system_prompt="You are a data extraction specialist. Return structured data.",
        )
        return response


browser_agent = BrowserAgent()
