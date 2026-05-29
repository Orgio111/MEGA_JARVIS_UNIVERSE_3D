"""
NVIDIA NIM API client — the AI brain of Jarvis.
Handles LLM reasoning, tool calling, and response generation.

Enhanced with:
- Dynamic model routing (model_router.py)
- Token usage tracking & cost optimization (token_tracker.py)
- Response caching for exact prompt matches
"""

import json
import logging
import time
from typing import Optional

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from app.config import settings
from app.llm.model_router import model_registry, fallback_executor, ModelRoute, TaskCategory
from app.llm.token_tracker import token_tracker, response_cache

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

    async def get_response(self, prompt: str, system_prompt: Optional[str] = None,
                           model: Optional[str] = None,
                           use_cache: bool = True) -> str:
        """Get a text response from the LLM with model routing and caching.
        
        Args:
            prompt: The prompt to send
            system_prompt: Optional system prompt
            model: Override the model (otherwise auto-routed)
            use_cache: Whether to check the response cache first
        """
        # Route to appropriate model
        route = model_registry.route(prompt, preferred_model=model)
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        # Check cache
        if use_cache:
            cached = response_cache.get(prompt, system_prompt, route.primary, 0.7)
            if cached:
                token_tracker.record_usage(
                    model=route.primary,
                    prompt_tokens=token_tracker.estimate_tokens(prompt),
                    completion_tokens=token_tracker.estimate_tokens(cached),
                    category=route.category,
                )
                return cached

        start = time.time()
        result = await fallback_executor.execute_with_fallback(
            route=route,
            messages=messages,
            temperature=0.7,
        )
        duration = (time.time() - start) * 1000

        try:
            content = result["choices"][0]["message"]["content"]
            prompt_tokens = token_tracker.estimate_tokens(prompt)
            completion_tokens = token_tracker.estimate_tokens(content)

            # Track usage
            token_tracker.record_usage(
                model=route.primary,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                duration_ms=duration,
                category=route.category,
            )

            # Cache for future
            if use_cache:
                response_cache.set(prompt, content, route.primary, system_prompt,
                                   prompt_tokens=prompt_tokens,
                                   completion_tokens=completion_tokens)

            return content
        except (KeyError, IndexError):
            error_msg = f"[NIM Error: {result.get('error', 'unknown')}]"
            logger.error(error_msg)
            return error_msg

    async def structured_response(self, prompt: str, system_prompt: str,
                                   model: Optional[str] = None) -> dict:
        """Get a structured JSON response from the LLM with model routing.
        
        Routes to a model that supports structured output.
        """
        # Route with structured output requirement
        route = model_registry.route(prompt, preferred_model=model, require_structured=True)
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt + "\n\nRespond in JSON format only."},
        ]

        # Check cache
        cached = response_cache.get(prompt, system_prompt, route.primary, 0.2)
        if cached:
            try:
                return json.loads(cached)
            except json.JSONDecodeError:
                pass

        start = time.time()
        result = await fallback_executor.execute_with_fallback(
            route=route,
            messages=messages,
            temperature=0.2,
        )
        duration = (time.time() - start) * 1000

        try:
            content = result["choices"][0]["message"]["content"]

            # Track usage
            token_tracker.record_usage(
                model=route.primary,
                prompt_tokens=token_tracker.estimate_tokens(prompt),
                completion_tokens=token_tracker.estimate_tokens(content),
                duration_ms=duration,
                category=route.category,
            )

            # Extract JSON from markdown if present
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()

            parsed = json.loads(content)

            # Cache successful parse
            response_cache.set(prompt, content, route.primary, system_prompt,
                               prompt_tokens=token_tracker.estimate_tokens(prompt),
                               completion_tokens=token_tracker.estimate_tokens(content))

            return parsed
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
