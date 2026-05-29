"""
NIM Model Router — dynamic model selection & fallback strategy.

Routes requests to the optimal model based on:
- Task type (code, research, creative, simple Q&A)
- Cost budget (cheap models for simple tasks)
- Required capability (reasoning, tool calling, structured output)
- Fallback chain (primary → secondary → offline local)
"""

import logging
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

from app.config import settings

logger = logging.getLogger(__name__)


# ─── Task Categories ─────────────────────────────────────────


class TaskCategory(Enum):
    SIMPLE_QA = "simple_qa"          # Quick answers, simple queries
    CODE_GENERATION = "code_gen"     # Writing code
    CODE_REVIEW = "code_review"      # Reviewing/debugging code
    RESEARCH = "research"            # Deep analysis & research
    CREATIVE = "creative"            # Creative writing, brainstorming
    STRUCTURED = "structured"        # JSON/structured output
    REASONING = "reasoning"          # Complex reasoning, planning
    SYSTEM = "system"                # System commands, orchestration


@dataclass
class ModelCapabilities:
    """Capabilities of a specific model."""
    name: str
    cost_per_1k_tokens: float = 0.0
    supports_tools: bool = False
    supports_streaming: bool = True
    supports_structured_output: bool = False
    max_tokens: int = 4096
    reasoning_level: int = 1  # 1=basic, 2=intermediate, 3=advanced
    latency_p50_ms: float = 500.0
    is_offline: bool = False


@dataclass
class ModelRoute:
    """Result of model routing."""
    primary: str
    fallbacks: list[str] = field(default_factory=list)
    category: str = ""
    reason: str = ""
    capabilities: ModelCapabilities = field(default_factory=ModelCapabilities)

    def to_dict(self) -> dict:
        return {
            "primary": self.primary,
            "fallbacks": self.fallbacks,
            "category": self.category,
            "reason": self.reason,
        }


# ─── Model Registry ──────────────────────────────────────────


class ModelRegistry:
    """Registry of available models with their capabilities."""

    def __init__(self):
        # Default models available via NVIDIA NIM
        self._models: dict[str, ModelCapabilities] = {
            "deepseek-ai/deepseek-v4-flash": ModelCapabilities(
                name="deepseek-ai/deepseek-v4-flash",
                cost_per_1k_tokens=0.0001,
                supports_tools=True,
                supports_streaming=True,
                supports_structured_output=True,
                max_tokens=8192,
                reasoning_level=3,
                latency_p50_ms=300,
            ),
            "mistralai/mixtral-8x22b-instruct-v0.1": ModelCapabilities(
                name="mistralai/mixtral-8x22b-instruct-v0.1",
                cost_per_1k_tokens=0.0004,
                supports_tools=True,
                supports_streaming=True,
                supports_structured_output=True,
                max_tokens=16384,
                reasoning_level=3,
                latency_p50_ms=600,
            ),
            "meta/llama-3.1-70b-instruct": ModelCapabilities(
                name="meta/llama-3.1-70b-instruct",
                cost_per_1k_tokens=0.0002,
                supports_tools=False,
                supports_streaming=True,
                supports_structured_output=False,
                max_tokens=4096,
                reasoning_level=2,
                latency_p50_ms=450,
            ),
            "meta/llama-3.1-8b-instruct": ModelCapabilities(
                name="meta/llama-3.1-8b-instruct",
                cost_per_1k_tokens=0.00005,
                supports_tools=False,
                supports_streaming=True,
                supports_structured_output=False,
                max_tokens=4096,
                reasoning_level=1,
                latency_p50_ms=200,
            ),
        }

        # Task → model routing rules
        self._routing_table: dict[TaskCategory, list[str]] = {
            TaskCategory.SIMPLE_QA: [
                "meta/llama-3.1-8b-instruct",
                "meta/llama-3.1-70b-instruct",
                "deepseek-ai/deepseek-v4-flash",
            ],
            TaskCategory.CODE_GENERATION: [
                "deepseek-ai/deepseek-v4-flash",
                "mistralai/mixtral-8x22b-instruct-v0.1",
                "meta/llama-3.1-70b-instruct",
            ],
            TaskCategory.CODE_REVIEW: [
                "deepseek-ai/deepseek-v4-flash",
                "mistralai/mixtral-8x22b-instruct-v0.1",
            ],
            TaskCategory.RESEARCH: [
                "mistralai/mixtral-8x22b-instruct-v0.1",
                "deepseek-ai/deepseek-v4-flash",
                "meta/llama-3.1-70b-instruct",
            ],
            TaskCategory.CREATIVE: [
                "mistralai/mixtral-8x22b-instruct-v0.1",
                "deepseek-ai/deepseek-v4-flash",
                "meta/llama-3.1-70b-instruct",
            ],
            TaskCategory.STRUCTURED: [
                "deepseek-ai/deepseek-v4-flash",
                "mistralai/mixtral-8x22b-instruct-v0.1",
            ],
            TaskCategory.REASONING: [
                "deepseek-ai/deepseek-v4-flash",
                "mistralai/mixtral-8x22b-instruct-v0.1",
                "meta/llama-3.1-70b-instruct",
            ],
            TaskCategory.SYSTEM: [
                "deepseek-ai/deepseek-v4-flash",
                "meta/llama-3.1-70b-instruct",
                "meta/llama-3.1-8b-instruct",
            ],
        }

    def register_model(self, name: str, capabilities: ModelCapabilities):
        """Register a custom model."""
        self._models[name] = capabilities

    def get_model(self, name: str) -> Optional[ModelCapabilities]:
        """Get model capabilities by name."""
        return self._models.get(name)

    def list_models(self) -> list[dict]:
        """List all registered models with their capabilities."""
        return [
            {
                "name": name,
                "cost_per_1k_tokens": caps.cost_per_1k_tokens,
                "supports_streaming": caps.supports_streaming,
                "supports_structured_output": caps.supports_structured_output,
                "max_tokens": caps.max_tokens,
                "reasoning_level": caps.reasoning_level,
            }
            for name, caps in self._models.items()
        ]

    def classify_task(self, task: str) -> TaskCategory:
        """Classify a task string into a category."""
        task_lower = task.lower()

        # Code-related keywords
        code_keywords = {"implement", "write code", "function", "class", "refactor",
                         "bug", "fix", "debug", "test", "api", "endpoint", "route"}
        # Research keywords
        research_keywords = {"research", "analyze", "compare", "investigate",
                             "study", "report", "find", "search"}
        # Reasoning keywords
        reasoning_keywords = {"why", "how does", "explain", "reason", "think",
                              "plan", "strategy", "what if", "compare"}
        # Creative keywords
        creative_keywords = {"write", "create", "design", "brainstorm", "poem",
                             "story", "creative", "imagine"}
        # Structured output keywords
        structured_keywords = {"json", "structured", "schema", "format", "parse"}

        # Simple Q&A (short, no complex keywords)
        if len(task.split()) <= 8 and not any(k in task_lower for k in code_keywords + research_keywords):
            return TaskCategory.SIMPLE_QA

        # Check for structured output (highest priority)
        if any(k in task_lower for k in structured_keywords):
            return TaskCategory.STRUCTURED

        # Check for code
        if any(k in task_lower for k in code_keywords):
            if any(k in task_lower for k in {"review", "check", "debug", "fix", "bug"}):
                return TaskCategory.CODE_REVIEW
            return TaskCategory.CODE_GENERATION

        # Check for reasoning
        if any(k in task_lower for k in reasoning_keywords):
            return TaskCategory.REASONING

        # Check for research
        if any(k in task_lower for k in research_keywords):
            return TaskCategory.RESEARCH

        # Check for creative
        if any(k in task_lower for k in creative_keywords):
            return TaskCategory.CREATIVE

        # System tasks
        if any(k in task_lower for k in {"command", "execute", "run", "system"}):
            return TaskCategory.SYSTEM

        return TaskCategory.SIMPLE_QA

    def route(self, task: str, preferred_model: Optional[str] = None,
              require_structured: bool = False) -> ModelRoute:
        """Route a task to the best model and fallbacks."""
        category = self.classify_task(task)
        models = self._routing_table.get(category, [])
        if not models:
            models = [settings.NIM_MODEL]

        preferred = preferred_model or settings.NIM_MODEL

        # If preferred model is specified and suitable, use it as primary
        primary = preferred
        fallbacks = []

        if preferred in models:
            # Preferred model is suitable; rest are fallbacks
            fallbacks = [m for m in models if m != preferred]
        else:
            # Preferred model not in routing table; use routing table
            primary = models[0] if models else preferred
            fallbacks = models[1:] if len(models) > 1 else []

        # For structured output, ensure primary supports it
        if require_structured:
            caps = self._models.get(primary)
            if caps and not caps.supports_structured_output:
                # Find first model that supports structured output
                for m in models:
                    c = self._models.get(m)
                    if c and c.supports_structured_output:
                        fallbacks = [m for m in models if m != m]
                        primary = m
                        break

        caps = self._models.get(primary, ModelCapabilities(name=primary))

        return ModelRoute(
            primary=primary,
            fallbacks=fallbacks,
            category=category.value,
            reason=f"Routed '{category.value}' → {primary}",
            capabilities=caps,
        )


# ─── Fallback Executor ───────────────────────────────────────


class FallbackExecutor:
    """Executes NIM calls with fallback chain support."""

    def __init__(self, registry: ModelRegistry):
        self._registry = registry

    async def execute_with_fallback(
        self,
        route: ModelRoute,
        messages: list,
        max_tokens: int = 2048,
        temperature: float = 0.7,
    ) -> dict:
        """Execute a model call with automatic fallback on failure.
        
        Tries primary → fallback[0] → fallback[1] → offline fallback.
        """
        from app.llm.nim_client import nim_client

        models_to_try = [route.primary] + route.fallbacks

        errors = []
        for model_name in models_to_try:
            try:
                result = await nim_client.chat(
                    messages=messages,
                    model=model_name,
                    temperature=temperature,
                    max_tokens=max_tokens,
                )
                if result and "choices" in result:
                    return result
            except Exception as e:
                logger.warning(f"Model {model_name} failed: {e}")
                errors.append(f"{model_name}: {e}")
                continue

        # All models failed — return offline fallback response
        logger.error(f"All models failed: {errors}")
        return {
            "choices": [{
                "message": {
                    "content": f"[All NIM models unavailable. Errors: {'; '.join(errors[-2:])}]"
                }
            }]
        }


# ─── Singleton ───────────────────────────────────────────────

model_registry = ModelRegistry()
fallback_executor = FallbackExecutor(model_registry)
