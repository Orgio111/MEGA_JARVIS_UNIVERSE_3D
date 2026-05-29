"""
NVIDIA NIM API client — the AI brain of Jarvis.
Handles LLM reasoning, tool calling, and response generation.
"""

import json
import logging
from typing import Optional

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from app.config import settings

logger = logging.getLogger(__name__)


class NIMClient:
    """Client for NVIDIA NIM API (the core LLM brain)."""

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or settings.NVIDIA_API_KEY
        self.url = settings.NIM_URL
        self.default_model = settings.NIM_MODEL
        self._client: Optional[httpx.AsyncClient] = None

    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create the shared async HTTP client with HTTP/2 and keepalive."""
        if self._client is None:
            limits = httpx.Limits(
                max_keepalive_connections=20,
                max_connections=100,
                keepalive_expiry=120.0,  # Keep idle connections alive for 2 minutes
            )
            self._client = httpx.AsyncClient(
                timeout=30.0,
                limits=limits,
                http2=True,  # Enable HTTP/2 for connection multiplexing
            )
        return self._client

    async def _call_api(self, payload: dict) -> dict:
        """Make an async HTTP request to the NIM API."""
        client = await self._get_client()
        response = await client.post(
            self.url,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
        )
        response.raise_for_status()
        return response.json()

    @retry(
        stop=stop_after_attempt(2),
        wait=wait_exponential(multiplier=0.5, min=0.5, max=5),
    )
    async def chat(
        self,
        messages: list,
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> dict:
        """Send a chat completion request to the NIM API."""
        if not self.api_key:
            return {
                "choices": [{
                    "message": {
                        "content": "[NIM API key not configured. Set NVIDIA_API_KEY in .env]"
                    }
                }]
            }

        return await self._call_api({
            "model": model or self.default_model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        })

    async def get_response(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        """Simple helper to get a text response from the LLM."""
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        result = await self.chat(messages)
        try:
            return result["choices"][0]["message"]["content"]
        except (KeyError, IndexError):
            return f"[NIM Error: {result.get('error', 'unknown')}]"

    async def structured_response(self, prompt: str, system_prompt: str) -> dict:
        """Get a structured JSON response from the LLM."""
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt + "\n\nRespond in JSON format only."},
        ]
        result = await self.chat(messages, temperature=0.2)
        try:
            content = result["choices"][0]["message"]["content"]
            # Extract JSON from markdown if present
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()
            return json.loads(content)
        except (KeyError, IndexError, json.JSONDecodeError) as e:
            return {"error": f"Failed to parse structured response: {e}"}

    async def warmup(self):
        """Pre-establish the connection pool to reduce cold-start latency.
        Makes a lightweight API call so subsequent requests reuse the warm connection.
        """
        if not self.api_key:
            logger.warning("⚠️ Cannot warmup NIM client: no API key configured")
            return

        try:
            logger.info("🔥 Warming up NIM connection pool...")
            client = await self._get_client()
            # Make a lightweight request to establish TLS + HTTP connection
            resp = await client.get(
                "https://integrate.api.nvidia.com/v1/models",
                headers={"Authorization": f"Bearer {self.api_key}"},
            )
            if resp.status_code == 200:
                data = resp.json()
                model_count = len(data.get("data", []))
                logger.info(f"✅ NIM connection pool warm. {model_count} models available.")
            else:
                logger.warning(f"⚠️ NIM warmup returned HTTP {resp.status_code}")
        except Exception as e:
            logger.warning(f"⚠️ NIM warmup failed (non-critical): {e}")

    async def close(self):
        """Close the underlying HTTP client session."""
        if self._client:
            await self._client.aclose()
            self._client = None


# Singleton instance
nim_client = NIMClient()
