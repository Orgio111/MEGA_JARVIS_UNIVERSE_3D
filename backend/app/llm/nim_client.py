"""
NVIDIA NIM API client — the AI brain of Jarvis.
Handles LLM reasoning, tool calling, and response generation.
"""

import json
from typing import Optional

import requests
from tenacity import retry, stop_after_attempt, wait_exponential

from app.config import settings


class NIMClient:
    """Client for NVIDIA NIM API (the core LLM brain)."""

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or settings.NVIDIA_API_KEY
        self.url = settings.NIM_URL
        self.default_model = settings.NIM_MODEL

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
    )
    def chat(
        self,
        messages: list,
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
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

        response = requests.post(
            self.url,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model or self.default_model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
            },
            timeout=60,
        )
        response.raise_for_status()
        return response.json()

    def get_response(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        """Simple helper to get a text response from the LLM."""
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        result = self.chat(messages)
        try:
            return result["choices"][0]["message"]["content"]
        except (KeyError, IndexError):
            return f"[NIM Error: {result.get('error', 'unknown')}]"

    def structured_response(self, prompt: str, system_prompt: str) -> dict:
        """Get a structured JSON response from the LLM."""
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt + "\n\nRespond in JSON format only."},
        ]
        result = self.chat(messages, temperature=0.2)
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


# Singleton instance
nim_client = NIMClient()
