"""
Research Agent — deep analysis, synthesis, and knowledge discovery specialist.
"""

import logging

from app.llm.nim_client import nim_client

logger = logging.getLogger(__name__)


class ResearchAgent:
    """Deep research and analysis agent."""

    async def execute(self, task: str, context: str = "") -> str:
        """Execute a research/analysis task."""
        full_prompt = task + context

        response = await nim_client.get_response(
            prompt=full_prompt,
            system_prompt="""You are a world-class research scientist and analyst.
Your responses are thorough, well-structured, and evidence-based.

Structure your research as:
1. Overview & Key Findings
2. Detailed Analysis
3. Evidence & Sources
4. Conclusions & Recommendations""",
        )
        return response

    async def synthesize(self, sources: list, question: str) -> str:
        """Synthesize information from multiple sources."""
        sources_text = "\n\n".join([f"Source {i+1}: {s}" for i, s in enumerate(sources)])

        response = await nim_client.get_response(
            prompt=f"""Synthesize the following sources to answer: {question}

Sources:
{sources_text[:4000]}

Provide:
- Synthesized answer
- Key insights
- Areas of agreement/disagreement
- Gaps in knowledge""",
            system_prompt="You are a research synthesis expert.",
        )
        return response

    async def analyze_trends(self, data: str, domain: str) -> str:
        """Analyze trends in data within a domain."""
        response = await nim_client.get_response(
            prompt=f"""Analyze trends in this {domain} data:

{data[:3000]}

Identify:
- Key patterns
- Emerging trends
- Anomalies
- Predictions""",
            system_prompt="You are a trend analysis expert.",
        )
        return response


research_agent = ResearchAgent()
